from django.db.models import Count, Exists, Max, OuterRef, Q, Sum
from django.utils import timezone

from .models import CompetencyEvidence, Skill, UserSkill


def available_skills(user):
    return Skill.objects.filter(is_active=True, category__is_active=True).filter(
        Q(source=Skill.Source.SYSTEM) | Q(source=Skill.Source.PRIVATE, owner=user)
    )


def owned_skills(user):
    return UserSkill.objects.filter(user=user).filter(
        Q(skill__source=Skill.Source.SYSTEM)
        | Q(skill__source=Skill.Source.PRIVATE, skill__owner=user)
    )


def portfolio(user):
    return (
        owned_skills(user)
        .select_related("skill__category")
        .annotate(
            last_practised_at=Max("practice_logs__practised_at"),
            practice_minutes=Sum("practice_logs__duration_minutes", default=0),
            practice_sessions=Count("practice_logs"),
            has_assessment_evidence=Exists(
                CompetencyEvidence.objects.filter(
                    user_skill_id=OuterRef("pk"),
                    source=CompetencyEvidence.Source.ASSESSMENT,
                )
            ),
        )
    )


def days_since(timestamp):
    return (timezone.localdate() - timezone.localdate(timestamp)).days if timestamp else None
