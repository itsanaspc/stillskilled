from django.db.models import Avg, Count, Exists, F, OuterRef, Q, Subquery
from django.shortcuts import get_object_or_404

from skills.selectors import owned_skills

from .models import AssessmentResult, AssessmentSchedule, AssessmentVersion


def published_versions(user):
    tracks = owned_skills(user).filter(is_archived=False, skill_id=OuterRef("assessment__skill_id"))
    return (
        AssessmentVersion.objects.filter(
            status=AssessmentVersion.Status.PUBLISHED,
            assessment__skill__is_active=True,
            assessment__skill__category__is_active=True,
            assessment__skill__source="system",
        )
        .select_related("assessment")
        .annotate(user_skill_id=Subquery(tracks.values("pk")[:1]))
        .order_by("title", "pk")
    )


def results_for(user):
    return AssessmentResult.objects.filter(
        attempt__user=user, attempt__user_skill__in=owned_skills(user)
    ).select_related("attempt__assessment_version__assessment")


def schedules_for(user):
    return (
        AssessmentSchedule.objects.filter(
            user_skill__in=owned_skills(user).filter(is_archived=False)
        )
        .select_related("user_skill__skill")
        .order_by(F("recommended_for").asc(nulls_last=True), "pk")
    )


def assessment_dashboard(user):
    from .serializers import result_summary, schedule_data

    results = results_for(user)
    upcoming = schedules_for(user).filter(status=AssessmentSchedule.Status.SCHEDULED)
    has_result = results.filter(attempt__user_skill_id=OuterRef("pk"))
    return {
        "completed_count": results.count(),
        "not_assessed_count": owned_skills(user)
        .filter(is_archived=False)
        .exclude(Exists(has_result))
        .count(),
        "recent_results": [result_summary(result) for result in results[:5]],
        "upcoming": [schedule_data(entry) for entry in upcoming[:5]],
    }


def statistics(user, user_skill):
    from .serializers import result_summary

    results = results_for(user)
    if user_skill:
        track = get_object_or_404(owned_skills(user), pk=user_skill)
        results = results.filter(attempt__user_skill=track)
    totals = results.aggregate(completed=Count("pk"), passed=Count("pk", filter=Q(passed=True)))
    groups = (
        results.order_by()
        .values(
            user_skill=F("attempt__user_skill_id"), skill_name=F("attempt__user_skill__skill__name")
        )
        .annotate(completed=Count("pk"), average=Avg("percentage"))
        .order_by("skill_name", "user_skill")
    )
    return {
        **totals,
        "recent": [result_summary(result) for result in results[:30]],
        "by_skill": [{**row, "average": round(float(row["average"]), 2)} for row in groups],
    }
