from django.utils import timezone

from .models import Role
from .policy import ADMIN_ROLES


def organisation(org, actor):
    if actor.state == "pending":
        return {
            "id": org.pk,
            "name": org.name,
            "kind": org.kind,
            "member_id": actor.pk,
            "role": actor.role,
            "state": actor.state,
        }
    return {
        "id": org.pk,
        "slug": org.slug,
        "name": org.name,
        "kind": org.kind,
        "description": org.description,
        "industry": org.industry,
        "website": org.website,
        "manager_requirements": org.manager_requirements,
        "archived_at": org.archived_at,
        "created_at": org.created_at,
        "member_id": actor.pk,
        "role": actor.role,
        "state": actor.state,
    }


def member(row, viewer):
    data = {
        "id": row.pk,
        "name": row.user.get_full_name(),
        "role": row.role,
        "state": row.state,
        "activated_at": row.activated_at,
    }
    if viewer.role in ADMIN_ROLES or viewer.pk == row.pk:
        data["email"] = row.user.email
    return data


def invitation(row):
    return {
        "id": row.pk,
        "role": row.role,
        "email": row.email,
        "team": row.team_id,
        "expires_at": row.expires_at,
        "state": "claimed"
        if row.accepted_at
        else "revoked"
        if row.revoked_at
        else "expired"
        if row.expires_at <= timezone.now()
        else "pending",
    }


def named(row):
    return {
        "id": row.pk,
        "name": row.name,
        "description": row.description,
        "archived_at": row.archived_at,
    }


def team(row, admin):
    data = {**named(row), "department": row.department}
    if admin and hasattr(row, "active_count"):
        data["member_count"] = row.active_count
        data["managers"] = [link.member_id for link in row.active_managers]
    elif admin:
        data["member_count"] = row.memberships.filter(member__state="active").count()
        data["managers"] = list(
            row.memberships.filter(member__state="active", member__role=Role.MANAGER).values_list(
                "member_id", flat=True
            )
        )
    return data


def version(row):
    return {
        "number": row.number,
        "created_at": row.created_at,
        "topics": row.topics,
        "difficulty": row.difficulty,
        "minimum_score": row.minimum_score,
        "minimum_coverage": row.minimum_coverage,
        "maximum_age_days": row.maximum_age_days,
        "reassess_days": row.reassess_days,
        "priority": row.priority,
        "target_date": row.target_date,
    }


def requirement(row):
    return {
        "id": row.pk,
        "skill": row.skill_id,
        "skill_name": row.skill.name,
        "team": row.team_id,
        "team_name": row.team.name if row.team_id else None,
        "job_role": row.job_role_id,
        "job_role_name": row.job_role.name if row.job_role_id else None,
        "archived_at": row.archived_at,
        "current": version(row.current[0] if hasattr(row, "current") else row.versions.first()),
    }
