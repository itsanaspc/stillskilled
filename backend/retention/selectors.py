from datetime import timedelta

from django.db.models import Count, Exists, F, Max, Min, OuterRef, Q, Subquery, Sum, Window
from django.db.models.functions import Coalesce, RowNumber, TruncDate

from assessments.models import AssessmentResponse, AssessmentSchedule, AssessmentVersion
from practice.models import PracticeLog
from skills.models import CompetencyEvidence, Skill, UserSkill

RESULT = "assessment_result"
ATTEMPT = RESULT + "__attempt"
VERSION = ATTEMPT + "__assessment_version"
GROUPING = (VERSION + "_id", RESULT + "__grading_method", RESULT + "__grading_version")


def active_tracks():
    return UserSkill.objects.filter(is_archived=False).filter(
        Q(skill__source=Skill.Source.SYSTEM)
        | Q(skill__source=Skill.Source.PRIVATE, skill__owner=F("user"))
    )


def tracks_with_availability(tracks):
    published = AssessmentVersion.objects.filter(
        assessment__skill_id=OuterRef("skill_id"),
        assessment__skill__source=Skill.Source.SYSTEM,
        assessment__skill__is_active=True,
        assessment__skill__category__is_active=True,
        status=AssessmentVersion.Status.PUBLISHED,
    )
    return tracks.select_related("skill").annotate(assessment_available=Exists(published))


def observations(track_ids, now):
    return CompetencyEvidence.objects.filter(
        user_skill_id__in=track_ids,
        source=CompetencyEvidence.Source.ASSESSMENT,
        measured_at__lte=now,
        measured_at=F(RESULT + "__completed_at"),
        **{
            ATTEMPT + "__status": "completed",
            ATTEMPT + "__user_skill_id": F("user_skill_id"),
            ATTEMPT + "__user_id": F("user_skill__user_id"),
            VERSION + "__assessment__skill_id": F("user_skill__skill_id"),
            VERSION + "__published_at__lte": F("measured_at"),
            VERSION + "__snapshot__has_keys": ["scope", "questions"],
        },
    ).order_by()


def suitable_observations(rows, min_coverage):
    responses = AssessmentResponse.objects.filter(
        attempt_id=OuterRef(RESULT + "__attempt_id")
    ).order_by()

    def count(response_rows):
        return Coalesce(
            Subquery(
                response_rows.values("attempt_id").annotate(total=Count("pk")).values("total")
            ),
            0,
        )

    return rows.annotate(
        question_count=count(responses),
        answered_count=count(responses.filter(answer__isnull=False)),
        answered_scaled=F("answered_count") * 100,
    ).filter(question_count__gt=0, answered_scaled__gte=F("question_count") * min_coverage)


def assessment_context(track_ids, now, parameters):
    observations_for_tracks = observations(track_ids, now)
    latest_dates = dict(
        observations_for_tracks.values("user_skill_id")
        .annotate(latest=Max("measured_at"))
        .values_list("user_skill_id", "latest")
    )
    suitable = suitable_observations(observations_for_tracks, parameters["min_coverage"])
    newest = list(
        suitable.annotate(
            rank=Window(
                RowNumber(),
                partition_by=F("user_skill_id"),
                order_by=[F("measured_at").desc(), F("pk").desc()],
            ),
        )
        .filter(rank=1)
        .select_related(RESULT, ATTEMPT, VERSION, VERSION + "__assessment")
    )
    if not newest:
        return {}, latest_dates, {}, set()
    recent = Q(measured_at__gte=now - timedelta(days=parameters["quality_recency_days"]))
    versions = {entry.assessment_result.attempt.assessment_version_id for entry in newest}
    comparison = (
        suitable.filter(
            **{VERSION + "_id__in": versions},
        )
        .values("user_skill_id", *GROUPING)
        .annotate(
            comparable=Count("pk"),
            recent=Count("pk", filter=recent),
            first_recent=Min("measured_at", filter=recent),
        )
    )
    cohorts = {(row["user_skill_id"], *(row[key] for key in GROUPING)): row for row in comparison}
    return (
        {entry.user_skill_id: entry for entry in newest},
        latest_dates,
        cohorts,
        overlap_tracks(newest),
    )


def overlap_tracks(baselines):
    questions_by_track = {
        row.user_skill_id: {
            item["id"]
            for item in row.assessment_result.attempt.assessment_version.snapshot["questions"]
        }
        for row in baselines
    }
    baseline_by_track = {row.user_skill_id: row for row in baselines}
    exposures = (
        AssessmentResponse.objects.filter(
            attempt__user_skill_id__in=questions_by_track,
            attempt__user_id=F("attempt__user_skill__user_id"),
            attempt__status="completed",
            question_version_id__in=set().union(*questions_by_track.values()),
        )
        .exclude(attempt_id__in=[row.assessment_result.attempt_id for row in baselines])
        .order_by()
        .values("attempt__user_skill_id", "question_version_id")
        .annotate(first_at=Min("attempt__completed_at"))
    )
    repeated = set()
    for item in exposures:
        track = item["attempt__user_skill_id"]
        if (
            item["question_version_id"] in questions_by_track[track]
            and item["first_at"] <= baseline_by_track[track].measured_at
        ):
            repeated.add(track)
    return repeated


def practice_context(track_ids, now):
    recent = Q(practised_at__gte=now - timedelta(days=28))
    rows = (
        PracticeLog.objects.filter(user_skill_id__in=track_ids, practised_at__lte=now)
        .order_by()
        .values("user_skill_id")
        .annotate(
            last_at=Max("practised_at"),
            total_minutes=Sum("duration_minutes"),
            recent_sessions=Count("pk", filter=recent),
            recent_active_days=Count(
                TruncDate("practised_at", tzinfo=now.tzinfo), distinct=True, filter=recent
            ),
        )
    )
    return {row.pop("user_skill_id"): row for row in rows}


def schedule_context(track_ids):
    return {
        row.user_skill_id: row
        for row in AssessmentSchedule.objects.filter(user_skill_id__in=track_ids)
    }
