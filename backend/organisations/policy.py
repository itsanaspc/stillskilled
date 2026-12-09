from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import NotFound, PermissionDenied

from .models import MemberJobRole, Membership, MembershipState, Organisation, Role, TeamMembership

ADMIN_ROLES = (Role.OWNER, Role.ADMIN)


def active_members(organisation):
    return Membership.objects.filter(organisation=organisation, state=MembershipState.ACTIVE)


def workspace(user, organisation_id, *, lock=False, allow_archived=False):
    organisations = Organisation.objects.all()
    if lock:
        organisations = organisations.select_for_update(of=("self",))
    if not allow_archived:
        organisations = organisations.filter(archived_at__isnull=True)
    org = get_object_or_404(
        organisations,
        pk=organisation_id,
        memberships__user=user,
        memberships__state=MembershipState.ACTIVE,
    )
    actor = get_object_or_404(active_members(org), user=user)
    if org.archived_at and actor.role != Role.OWNER:
        raise NotFound()
    return org, actor


def require_role(actor, *roles):
    if actor.role not in roles:
        raise PermissionDenied("Your organisation role cannot perform this action.")


def can_manage_membership(actor, target_role):
    require_role(actor, *ADMIN_ROLES)
    if target_role == Role.OWNER or (target_role == Role.ADMIN and actor.role != Role.OWNER):
        raise PermissionDenied(
            "Only the owner can manage administrators. Use ownership transfer to change the owner."
        )


def team_ids(member):
    return TeamMembership.objects.filter(
        member=member, team__organisation=member.organisation, team__archived_at__isnull=True
    ).values_list("team_id", flat=True)


def scoped_teams(org, actor):
    teams = org.teams.all()
    return teams if actor.role in ADMIN_ROLES else teams.filter(pk__in=team_ids(actor))


def scoped_members(org, actor):
    members = active_members(org)
    if actor.role in ADMIN_ROLES:
        return org.memberships.all()
    if actor.role == Role.MANAGER:
        return members.filter(
            Q(pk=actor.pk) | Q(team_memberships__team_id__in=team_ids(actor))
        ).distinct()
    return members.filter(pk=actor.pk)


def job_ids(member):
    return MemberJobRole.objects.filter(
        member=member,
        job_role__organisation=member.organisation,
        job_role__archived_at__isnull=True,
    ).values_list("job_role_id", flat=True)


def record(org, actor, event, obj=None):
    from .models import AuditEvent

    return AuditEvent.objects.create(
        organisation=org, actor=actor.user, event=event, object_id=str(obj.pk) if obj else ""
    )
