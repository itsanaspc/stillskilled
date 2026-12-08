from collections import Counter, defaultdict
from datetime import UTC, timedelta

from django.db.models import Count, F, OuterRef, Q, Subquery
from django.utils.crypto import salted_hmac

from assessments.exposure import question_overlap
from assessments.models import AssessmentAttempt
from practice.models import PracticeLog

from .consent import POLICY_VERSION
from .models import ResearchConsentEvent

ELIGIBILITY_VERSION = "consecutive-same-form-v1"
SCHEMA_VERSION = "longitudinal-v1"
MINIMUM_GAP = timedelta(days=1)
MINIMUM_COVERAGE_PERCENT = 50
BATCH_SIZE = 100
FEATURE_FIELDS = {
    "pair_id": "Key joining this row to labels.csv.",
    "participant": "Pseudonym for grouping by participant across exports in one installation.",
    "tracked_skill": "Pseudonym for the member's tracked skill.",
    "catalogue_skill": "Public system catalogue skill ID.",
    "assessment_version": "Database ID of the common published assessment version.",
    "difficulty": "Published difficulty.",
    "grading_method": "Server grading method of the baseline.",
    "grading_version": "Immutable server grader version.",
    "prediction_cutoff_utc_date": "UTC date on which the follow-up started. Only information known before its start is used.",
    "baseline_score": "Observed baseline percentage.",
    "baseline_answered": "Number of baseline questions with a saved answer.",
    "baseline_questions": "Number of questions assigned at baseline.",
    "elapsed_days": "Days between baseline completion and follow-up start.",
    "repeated_questions": "Question-version IDs shared by the baseline and follow-up form.",
    "followup_assigned_questions": "Questions registered in the published follow-up form, known at start.",
    "practice_between_status": "Whether log entries are available in the interval. Unknown does not imply inactivity.",
    "practice_sessions_between": "Count of available logs in the interval. Empty means no eligible records were available.",
    "practice_minutes_between": "Sum of available log minutes in the interval. Empty means no eligible records were available.",
    "days_since_last_recorded_practice": "Days from the most recent available practice log to cutoff. Empty means unknown.",
}
LABEL_FIELDS = {
    "pair_id": "Key joining this row to features.csv.",
    "followup_score": "Observed percentage after the follow-up was graded. Outcome, never an input.",
    "followup_answered": "Number of answered questions after follow-up completion. Quality metadata, never an input.",
    "label_available_utc_date": "UTC date when the follow-up result became available. Use for chronological evaluation.",
}


def pseudonym(domain, value):
    return salted_hmac(
        f"stillskilled.research.{SCHEMA_VERSION}.{domain}", str(value), algorithm="sha256"
    ).hexdigest()


def consenting_events(now):
    latest = ResearchConsentEvent.objects.filter(
        user_id=OuterRef("user_id"),
        recorded_at__lte=now,
    ).order_by("-recorded_at", "-pk")
    return (
        ResearchConsentEvent.objects.filter(
            user__is_active=True,
            user__is_staff=False,
            participating=True,
            policy_version=POLICY_VERSION,
            pk=Subquery(latest.values("pk")[:1]),
        )
        .exclude(user__email__iendswith=".invalid")
        .order_by("pk")
    )


def completions(accounts, now, skill):
    rows = AssessmentAttempt.objects.filter(
        user_id__in=accounts,
        status=AssessmentAttempt.Status.COMPLETED,
        completed_at__lte=now,
        user_skill__user_id=F("user_id"),
        user_skill__skill_id=F("assessment_version__assessment__skill_id"),
        user_skill__skill__source="system",
    )
    if skill is not None:
        rows = rows.filter(user_skill__skill_id=skill)
    return (
        rows.select_related("assessment_version__assessment", "result__evidence")
        .annotate(
            answered=Count("responses", filter=Q(responses__answer__isnull=False)),
        )
        .order_by("user_id", "user_skill_id", "completed_at", "pk")
    )


def observation_reason(attempt, consented_at):
    if attempt.started_at < consented_at:
        return "before_current_consent"
    if not hasattr(attempt, "result") or not hasattr(attempt.result, "evidence"):
        return "missing_result_or_evidence"
    result = attempt.result
    evidence = result.evidence
    version = attempt.assessment_version
    if (
        not version.published_at
        or not version.published_at
        <= attempt.started_at
        < attempt.completed_at
        == result.completed_at
        == evidence.measured_at
        or evidence.user_skill_id != attempt.user_skill_id
        or evidence.source != "assessment"
        or not version.snapshot.get("scope")
    ):
        return "invalid_observation_provenance"
    question_count = len(version.snapshot.get("questions", []))
    if (
        not question_count
        or not MINIMUM_COVERAGE_PERCENT * question_count
        <= attempt.answered * 100
        <= question_count * 100
    ):
        return "inadequate_answer_coverage"
    return None


def pair_reason(baseline, followup):
    if baseline.assessment_version_id != followup.assessment_version_id:
        return "different_assessment_version"
    left, right = baseline.result, followup.result
    if (left.grading_method, left.grading_version) != (right.grading_method, right.grading_version):
        return "different_grader"
    if followup.started_at <= baseline.completed_at:
        return "overlapping_attempts"
    if followup.started_at - baseline.completed_at < MINIMUM_GAP:
        return "gap_under_one_day"
    return None


def days(delta):
    return round(delta.total_seconds() / 86400, 3)


def practice_features(logs, consented_at, earlier, cutoff):
    known = [
        row
        for row in logs
        if consented_at <= row["practised_at"] < cutoff
        and row["created_at"] < cutoff
        and row["updated_at"] < cutoff
    ]
    interval = [row for row in known if earlier <= row["practised_at"]]
    last = max((row["practised_at"] for row in known), default=None)
    return {
        "practice_between_status": "recorded" if interval else "unknown",
        "practice_sessions_between": len(interval) if interval else None,
        "practice_minutes_between": sum(row["duration_minutes"] for row in interval)
        if interval
        else None,
        "days_since_last_recorded_practice": days(cutoff - last) if last else None,
    }


def utc_date(stamp):
    return stamp.astimezone(UTC).date().isoformat()


def rows_for_pair(baseline, followup, activity):
    version = baseline.assessment_version
    left, right = baseline.result, followup.result
    pair_id = pseudonym("pair", f"{baseline.user_id}:{baseline.pk}:{followup.pk}")
    repeated, assigned = question_overlap(version.snapshot, followup.assessment_version.snapshot)
    return {
        "pair_id": pair_id,
        "participant": pseudonym("participant", baseline.user_id),
        "tracked_skill": pseudonym("tracked-skill", f"{baseline.user_id}:{baseline.user_skill_id}"),
        "catalogue_skill": version.assessment.skill_id,
        "assessment_version": version.pk,
        "difficulty": version.difficulty,
        "grading_method": left.grading_method,
        "grading_version": left.grading_version,
        "prediction_cutoff_utc_date": utc_date(followup.started_at),
        "baseline_score": float(left.percentage),
        "baseline_answered": baseline.answered,
        "baseline_questions": len(version.snapshot["questions"]),
        "elapsed_days": days(followup.started_at - baseline.completed_at),
        "repeated_questions": repeated,
        "followup_assigned_questions": assigned,
        **activity,
    }, {
        "pair_id": pair_id,
        "followup_score": float(right.percentage),
        "followup_answered": followup.answered,
        "label_available_utc_date": utc_date(right.completed_at),
    }


class Readiness:
    def __init__(self):
        self.participants = set()
        self.counts = Counter()
        self.exclusions = Counter()
        self.skills = Counter()
        self.difficulty = Counter()
        self.gaps = Counter()
        self.overlaps = Counter()

    def include(self, features):
        self.participants.add(features["participant"])
        self.counts["eligible_pairs"] += 1
        self.skills[str(features["catalogue_skill"])] += 1
        self.difficulty[features["difficulty"]] += 1
        gap = features["elapsed_days"]
        self.gaps[
            "1–6 days"
            if gap < 7
            else "7–29 days"
            if gap < 30
            else "30–89 days"
            if gap < 90
            else "90+ days"
        ] += 1
        assigned, repeated = features["followup_assigned_questions"], features["repeated_questions"]
        self.overlaps[
            "complete overlap"
            if assigned == repeated
            else "partial overlap"
            if repeated
            else "no overlap"
        ] += 1
        self.counts["missing_interval_practice"] += features["practice_between_status"] == "unknown"
        self.counts["missing_last_practice"] += (
            features["days_since_last_recorded_practice"] is None
        )

    def report(self):
        count = self.counts["eligible_pairs"]
        return {
            "eligibility_version": ELIGIBILITY_VERSION,
            "consent_policy": POLICY_VERSION,
            "consenting_participants": self.counts["consenting_participants"],
            "completed_assessments": self.counts["completed_assessments"],
            "eligible_pairs": count,
            "represented_participants": len(self.participants),
            "skill_coverage": dict(self.skills),
            "difficulty_distribution": dict(self.difficulty),
            "elapsed_time_distribution": dict(self.gaps),
            "question_overlap_distribution": dict(self.overlaps),
            "missing_data_rates": {
                field: round(self.counts["missing_" + field] / count, 4) if count else None
                for field in ("interval_practice", "last_practice")
            },
            "exclusion_reasons": dict(self.exclusions),
            "readiness": "requires empirical review" if count else "insufficient data",
            "limitations": [
                "Opt-in and repeat-attempt selection may not represent all members.",
                "Same-version pairs can reuse questions. Familiarity may influence outcomes.",
                "Missing practice logs do not establish inactivity.",
                "Counts alone do not establish statistical adequacy.",
            ],
        }


def build_dataset(now, report, skill=None):
    for features, label, _ in build_dataset_with_lineage(now, report, skill):
        yield features, label


def build_dataset_with_lineage(now, report, skill=None):
    """Reuse eligibility and expose exact lineage to authorized server-side preparation only."""
    events = consenting_events(now)
    last_pk = 0
    while cohort := list(
        events.filter(pk__gt=last_pk).values("pk", "user_id", "recorded_at")[:BATCH_SIZE]
    ):
        last_pk = cohort[-1]["pk"]
        accounts = {row["user_id"]: row["recorded_at"] for row in cohort}
        report.counts["consenting_participants"] += len(cohort)
        practices = defaultdict(list)
        for log in (
            PracticeLog.objects.filter(
                user_skill__user_id__in=accounts,
                practised_at__lt=now,
                practised_at__gte=min(accounts.values()),
            )
            .order_by()
            .values("user_skill_id", "practised_at", "created_at", "updated_at", "duration_minutes")
            .iterator()
        ):
            practices[log["user_skill_id"]].append(log)
        previous = {}
        for attempt in completions(accounts, now, skill).iterator(chunk_size=100):
            consented_at = accounts[attempt.user_id]
            if attempt.started_at >= consented_at:
                report.counts["completed_assessments"] += 1
            reason = observation_reason(attempt, consented_at)
            track = attempt.user_skill_id
            if reason:
                report.exclusions[reason] += 1
                continue
            baseline = previous.get(track)
            previous[track] = attempt
            if baseline is None:
                report.exclusions["no_prior_suitable_attempt"] += 1
                continue
            reason = pair_reason(baseline, attempt)
            if reason:
                report.exclusions[reason] += 1
                continue
            activity = practice_features(
                practices[track], consented_at, baseline.completed_at, attempt.started_at
            )
            features, label = rows_for_pair(baseline, attempt, activity)
            report.include(features)
            yield (
                features,
                label,
                {
                    "baseline_attempt": baseline.pk,
                    "followup_attempt": attempt.pk,
                    "window_start": baseline.started_at.astimezone(UTC),
                    "baseline_end": baseline.completed_at.astimezone(UTC),
                    "cutoff": attempt.started_at.astimezone(UTC),
                    "label_at": attempt.result.completed_at.astimezone(UTC),
                    "scope": baseline.assessment_version.snapshot["scope"],
                },
            )
