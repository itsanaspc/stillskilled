from datetime import UTC, date, timedelta

from django.db.models import Count, Max, Q, Sum
from django.db.models.functions import TruncWeek
from django.shortcuts import get_object_or_404
from django.utils import timezone

from assessments.selectors import assessment_dashboard
from core.records import start_of_day
from skills.models import CompetencyEvidence, Proficiency
from skills.selectors import days_since, owned_skills, portfolio

from .models import PracticeLog
from .serializers import PracticeFilters


def owned_logs(user):
    return PracticeLog.objects.filter(user_skill__in=owned_skills(user))


def filtered_logs(user, params):
    query = PracticeFilters(data=params)
    query.is_valid(raise_exception=True)
    selection = query.validated_data
    logs = owned_logs(user)
    if skill := selection.get("skill"):
        tracked = get_object_or_404(owned_skills(user), pk=skill)
        logs = logs.filter(user_skill=tracked)
    if day := selection.get("from_date"):
        logs = logs.filter(practised_at__gte=start_of_day(day))
    if (day := selection.get("to_date")) and day != date.max:
        logs = logs.filter(practised_at__lt=start_of_day(day + timedelta(days=1)))
    return logs


def week_start(today):
    return today - timedelta(days=today.weekday())


def practice_stats(logs, today):
    week = Q(practised_at__gte=start_of_day(week_start(today)))
    month = Q(practised_at__gte=start_of_day(today.replace(day=1)))
    stats = logs.aggregate(
        total_minutes=Sum("duration_minutes", default=0),
        session_count=Count("pk"),
        last_practised_at=Max("practised_at"),
        weekly_minutes=Sum("duration_minutes", filter=week, default=0),
        weekly_sessions=Count("pk", filter=week),
        monthly_minutes=Sum("duration_minutes", filter=month, default=0),
    )
    stats["days_since_practice"] = days_since(stats["last_practised_at"])
    return stats


def practice_activity(logs, today):
    latest_week = week_start(today)
    first_week = latest_week - timedelta(weeks=11)
    grouped = (
        logs.filter(practised_at__gte=start_of_day(first_week))
        .order_by()
        .annotate(week=TruncWeek("practised_at", tzinfo=UTC))
        .values("week")
        .annotate(minutes=Sum("duration_minutes"), sessions=Count("pk"))
    )
    by_week = {item["week"].date(): item for item in grouped}
    periods = [first_week + timedelta(weeks=offset) for offset in range(12)]
    return [
        {
            "week_of": period.isoformat(),
            "minutes": by_week.get(period, {}).get("minutes", 0),
            "sessions": by_week.get(period, {}).get("sessions", 0),
        }
        for period in periods
    ]


def dashboard(user):
    today = timezone.localdate()
    tracks = owned_skills(user)
    logs = owned_logs(user)
    active = tracks.filter(is_archived=False)
    counts = tracks.aggregate(
        active_count=Count("pk", filter=Q(is_archived=False)),
        archived_count=Count("pk", filter=Q(is_archived=True)),
    )
    no_practice = active.filter(practice_logs__isnull=True)
    recent = (
        portfolio(user).filter(last_practised_at__isnull=False).order_by("-last_practised_at", "pk")
    )
    levels = dict(
        active.order_by()
        .values("proficiency")
        .annotate(count=Count("pk"))
        .values_list("proficiency", "count")
    )
    return {
        **counts,
        "no_practice_count": no_practice.count(),
        "no_practice_skills": list(
            no_practice.order_by("skill__normalized_name", "pk").values("id", "skill__name")[:5]
        ),
        "recent_skills": [
            {
                "id": skill.pk,
                "name": skill.skill.name,
                "last_practised_at": skill.last_practised_at,
                "is_archived": skill.is_archived,
            }
            for skill in recent[:5]
        ],
        "practice": practice_stats(logs, today),
        "practice_activity": practice_activity(logs, today),
        "proficiency_distribution": [
            {"level": level, "count": levels.get(level, 0)} for level in [None, *Proficiency.values]
        ],
        "has_assessment_evidence": CompetencyEvidence.objects.filter(
            user_skill__in=tracks,
            source=CompetencyEvidence.Source.ASSESSMENT,
        ).exists(),
        "assessments": assessment_dashboard(user),
    }
