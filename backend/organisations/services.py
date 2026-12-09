import hashlib
import secrets
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from assessments.models import AssessmentResult, AssessmentVersion
from learning.models import ActivityTemplate, Resource
from skills.models import Skill

from .models import (
    Assignment,
    EvidenceGrant,
    Invitation,
    MemberJobRole,
    Membership,
    MembershipState,
    Organisation,
    Requirement,
    Role,
    TeamMembership,
)
from .policy import (
    ADMIN_ROLES,
    active_members,
    can_manage_membership,
    job_ids,
    record,
    require_role,
    scoped_teams,
    team_ids,
)


def save_unique(save, message):
    try:
        with transaction.atomic():
            return save()
    except IntegrityError as exc:
        raise ValidationError(message) from exc


@transaction.atomic
def create_workspace(user, data):
    org = save_unique(
        lambda: Organisation.objects.create(**data), "That organisation slug is unavailable."
    )
    owner = Membership.objects.create(
        organisation=org,
        user=user,
        role=Role.OWNER,
        state=MembershipState.ACTIVE,
        activated_at=timezone.now(),
    )
    record(org, owner, "organisation_created", org)
    return org, owner


def transfer(org, actor, member_id):
    require_role(actor, Role.OWNER)
    new_owner = get_object_or_404(active_members(org).exclude(pk=actor.pk), pk=member_id)
    actor.role = Role.ADMIN
    actor.save(update_fields=["role", "updated_at"])
    new_owner.role = Role.OWNER
    new_owner.save(update_fields=["role", "updated_at"])
    record(org, actor, "ownership_transferred", new_owner)


def token_hash(token):
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def issue_invitation(org, actor, data):
    email = data["email"].lower()
    role = data["role"]
    can_manage_membership(actor, role)
    team = (
        get_object_or_404(org.teams.filter(archived_at__isnull=True), pk=data["team"])
        if data.get("team")
        else None
    )
    now = timezone.now()
    if org.memberships.filter(
        user__email__iexact=email, state__in=(MembershipState.ACTIVE, MembershipState.PENDING)
    ).exists():
        raise ValidationError(
            "That account already has a membership or a claim awaiting confirmation."
        )
    if org.invitations.filter(
        email=email, expires_at__gt=now, accepted_at__isnull=True, revoked_at__isnull=True
    ).exists():
        raise ValidationError("Revoke the existing invitation before issuing another.")
    token = secrets.token_urlsafe(32)
    invite = Invitation.objects.create(
        organisation=org,
        email=email,
        role=role,
        team=team,
        token_hash=token_hash(token),
        expires_at=now + timedelta(hours=data["expires_hours"]),
    )
    record(org, actor, "invitation_created", invite)
    return invite, token


@transaction.atomic
def claim_invitation(user, token):
    digest = token_hash(token)
    invalid = ValidationError("This invitation is unavailable for the signed-in account.")
    org_id = (
        Invitation.objects.filter(token_hash=digest)
        .values_list("organisation_id", flat=True)
        .first()
    )
    if not org_id:
        raise invalid
    org = Organisation.objects.select_for_update().get(pk=org_id)
    now = timezone.now()
    invite = org.invitations.filter(
        token_hash=digest,
        email=user.email.lower(),
        expires_at__gt=now,
        accepted_at__isnull=True,
        revoked_at__isnull=True,
    ).first()
    if org.archived_at or not invite:
        raise invalid
    member, created = Membership.objects.get_or_create(
        organisation=org, user=user, defaults={"role": invite.role}
    )
    if not created:
        if member.state != MembershipState.REMOVED:
            raise invalid
        member.state = MembershipState.PENDING
        member.role = invite.role
        member.activated_at = None
        member.save(update_fields=["state", "role", "activated_at", "updated_at"])
    invite.accepted_member = member
    invite.accepted_at = now
    invite.save(update_fields=["accepted_member", "accepted_at", "updated_at"])
    record(org, member, "invitation_claimed", invite)
    return member


def activate(org, actor, member):
    can_manage_membership(actor, member.role)
    if member.state != MembershipState.PENDING or actor.pk == member.pk:
        raise ValidationError("This membership cannot be activated.")
    invite = org.invitations.filter(accepted_member=member).order_by("-accepted_at").first()
    if not invite or invite.email != member.user.email.lower():
        raise ValidationError("The invitation email no longer matches this account.")
    member.state = MembershipState.ACTIVE
    member.activated_at = timezone.now()
    member.save(update_fields=["state", "activated_at", "updated_at"])
    if invite.team_id and not invite.team.archived_at:
        TeamMembership.objects.get_or_create(team=invite.team, member=member)
        record(org, actor, "team_member_added", invite.team)
    record(org, actor, "membership_activated", member)


def remove_member(org, actor, member):
    can_manage_membership(actor, member.role)
    if member.state == MembershipState.REMOVED:
        return
    now = timezone.now()
    member.state = MembershipState.REMOVED
    member.save(update_fields=["state", "updated_at"])
    TeamMembership.objects.filter(member=member).delete()
    MemberJobRole.objects.filter(member=member).delete()
    member.evidence_grants.filter(revoked_at__isnull=True).update(revoked_at=now)
    member.assignments.filter(cancelled_at__isnull=True).update(cancelled_at=now)
    record(org, actor, "membership_removed", member)


def applicable_requirements(org, member):
    return org.requirements.filter(archived_at__isnull=True).filter(
        Q(team__isnull=True, job_role__isnull=True)
        | Q(team_id__in=team_ids(member))
        | Q(job_role_id__in=job_ids(member))
    )


def catalogue_skill(pk):
    return get_object_or_404(
        Skill.objects.filter(source=Skill.Source.SYSTEM, is_active=True), pk=pk
    )


def standard_forms(skill_id, difficulty=None):
    rows = AssessmentVersion.objects.filter(
        assessment__skill_id=skill_id, published_at__isnull=False
    )
    return rows.filter(difficulty=difficulty) if difficulty else rows


def form_topics(form):
    return {
        q["topic"].strip().casefold() for q in form.snapshot.get("questions", []) if q.get("topic")
    }


def validate_topics(requirement, data):
    topics = data.get("topics", [])
    if topics:
        known = set().union(*(form_topics(form) for form in standard_forms(requirement.skill_id)))
        if not set(topics) <= known:
            raise ValidationError(
                {"topics": "Use published standard assessment topics for this catalogue skill."}
            )


def requirement_permission(org, actor, team_id):
    if actor.role in ADMIN_ROLES:
        return
    if (
        actor.role != Role.MANAGER
        or not org.manager_requirements
        or not team_id
        or not scoped_teams(org, actor).filter(pk=team_id, archived_at__isnull=True).exists()
    ):
        raise PermissionDenied("Your role cannot edit requirements for this scope.")


def new_requirement(org, actor, data):
    team_id, job_id = data.pop("team", None), data.pop("job_role", None)
    requirement_permission(org, actor, team_id)
    team = (
        get_object_or_404(org.teams.filter(archived_at__isnull=True), pk=team_id)
        if team_id
        else None
    )
    job = (
        get_object_or_404(org.job_roles.filter(archived_at__isnull=True), pk=job_id)
        if job_id
        else None
    )
    requirement = Requirement.objects.create(
        organisation=org, skill=catalogue_skill(data.pop("skill")), team=team, job_role=job
    )
    version_requirement(org, actor, requirement, data)
    return requirement


def version_requirement(org, actor, requirement, data):
    requirement_permission(org, actor, requirement.team_id)
    if (
        requirement.archived_at
        or (requirement.team_id and requirement.team.archived_at)
        or (requirement.job_role_id and requirement.job_role.archived_at)
    ):
        raise ValidationError("This requirement or its scope is archived.")
    validate_topics(requirement, data)
    latest = requirement.versions.first()
    version = requirement.versions.create(number=latest.number + 1 if latest else 1, **data)
    record(org, actor, "requirement_version_created", version)
    return version


def qualified_results(user):
    return AssessmentResult.objects.filter(
        attempt__user=user,
        attempt__status="completed",
        attempt__assessment_version__published_at__isnull=False,
        attempt__assessment_version__assessment__skill__source=Skill.Source.SYSTEM,
    )


def share_result(org, actor, result_id):
    skills = applicable_requirements(org, actor).values("skill_id")
    result = get_object_or_404(
        qualified_results(actor.user).filter(
            attempt__assessment_version__assessment__skill_id__in=skills
        ),
        pk=result_id,
    )
    grant, _ = EvidenceGrant.objects.update_or_create(
        member=actor, result=result, defaults={"revoked_at": None}
    )
    record(org, actor, "evidence_shared", grant)
    return grant


def new_assignment(org, actor, data):
    require_role(actor, *ADMIN_ROLES, Role.MANAGER)
    member = get_object_or_404(active_members(org), pk=data.pop("member"))
    requirement = get_object_or_404(
        applicable_requirements(org, member), pk=data.pop("requirement")
    )
    if actor.role == Role.MANAGER and requirement.job_role_id:
        raise NotFound()
    team_id = data.pop("team", None) or requirement.team_id
    team = None
    if team_id:
        team = get_object_or_404(
            scoped_teams(org, actor).filter(pk__in=team_ids(member), archived_at__isnull=True),
            pk=team_id,
        )
    if actor.role == Role.MANAGER and not team:
        raise PermissionDenied("Select a team you manage for this assignment.")
    if requirement.team_id and requirement.team_id != team_id:
        raise ValidationError("The assignment team must match the requirement scope.")
    version = requirement.versions.first()
    assessment_id = data.pop("assessment_version", None)
    activity_id = data.pop("activity", None)
    resource_id = data.pop("resource", None)
    kind = data["kind"]
    if (
        bool(assessment_id) != (kind in (Assignment.Kind.ASSESSMENT, Assignment.Kind.REASSESS))
        or bool(activity_id) != (kind == Assignment.Kind.PRACTICE)
        or bool(resource_id) != (kind == Assignment.Kind.RESOURCE)
    ):
        raise ValidationError("Choose the catalogue item required by the assignment type.")
    if assessment_id:
        form = get_object_or_404(
            standard_forms(requirement.skill_id, version.difficulty),
            pk=assessment_id,
            status=AssessmentVersion.Status.PUBLISHED,
        )
        if not set(version.topics) <= form_topics(form):
            raise ValidationError("The assessment does not cover all required topics.")
        data["assessment_version"] = form
    if activity_id:
        data["activity"] = get_object_or_404(
            ActivityTemplate.objects.filter(
                active=True,
                topic__skill_id=requirement.skill_id,
                resource__active=True,
                resource__verification=Resource.Verification.VERIFIED,
            ),
            pk=activity_id,
        )
    if resource_id:
        data["resource"] = get_object_or_404(
            Resource.objects.filter(
                active=True,
                topic__skill_id=requirement.skill_id,
                verification=Resource.Verification.VERIFIED,
            ),
            pk=resource_id,
        )
    assignment = Assignment.objects.create(
        member=member, team=team, requirement_version=version, **data
    )
    record(org, actor, "assignment_created", assignment)
    return assignment


def revoke_invitation(org, actor, invite):
    can_manage_membership(actor, invite.role)
    if invite.accepted_at:
        raise ValidationError("Use membership removal to withdraw an accepted invitation.")
    if not invite.revoked_at:
        invite.revoked_at = timezone.now()
        invite.save(update_fields=["revoked_at", "updated_at"])
        record(org, actor, "invitation_revoked", invite)


def manage_team_link(org, actor, team, member_id, remove):
    require_role(actor, *ADMIN_ROLES)
    member = get_object_or_404(active_members(org), pk=member_id)
    if remove:
        team.memberships.filter(member=member).delete()
    else:
        if team.archived_at:
            raise NotFound()
        TeamMembership.objects.get_or_create(team=team, member=member)
    record(org, actor, "team_member_removed" if remove else "team_member_added", team)


def manage_job_link(org, actor, job, member_id, remove):
    require_role(actor, *ADMIN_ROLES)
    member = get_object_or_404(active_members(org), pk=member_id)
    if remove:
        job.memberships.filter(member=member).delete()
    else:
        if job.archived_at:
            raise NotFound()
        MemberJobRole.objects.get_or_create(job_role=job, member=member)
    record(org, actor, "job_member_removed" if remove else "job_member_added", job)
