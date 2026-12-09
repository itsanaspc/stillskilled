import csv

from django.db import transaction
from django.db.models import Count, F, Prefetch, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import NotFound, PermissionDenied, Throttled, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from assessments.models import AssessmentVersion
from core.api import PrivateResponseView
from core.rate_limit import consume_attempt
from learning.models import ActivityTemplate, Resource

from . import forms, services
from . import representation as show
from .models import (
    EvidenceGrant,
    Membership,
    MembershipState,
    RequirementVersion,
    Role,
    TeamMembership,
)
from .policy import (
    ADMIN_ROLES,
    active_members,
    job_ids,
    record,
    require_role,
    scoped_members,
    scoped_teams,
    team_ids,
    workspace,
)
from .reporting import (
    assignment_output,
    csv_safe,
    grouped_grants,
    report,
    visible_assignments,
    visible_requirements,
)


class Pages(PageNumberPagination):
    page_size = 30
    page_size_query_param = "page_size"
    max_page_size = 100


def paged(request, rows, represent):
    pager = Pages()
    return pager.get_paginated_response(
        [represent(row) for row in pager.paginate_queryset(rows, request)]
    )


def param_id(request, key):
    if key not in request.query_params:
        return None
    return serializers.IntegerField(min_value=1, max_value=2**63 - 1).run_validation(
        request.query_params[key]
    )


def rate_limit(scope, user, policy):
    remaining = consume_attempt(scope, str(user.pk), policy=policy)
    if remaining:
        raise Throttled(wait=remaining)


class DirectoryView(PrivateResponseView):
    def get(self, request):
        memberships = (
            Membership.objects.filter(user=request.user)
            .filter(
                Q(state=MembershipState.PENDING, organisation__archived_at__isnull=True)
                | Q(state=MembershipState.ACTIVE, organisation__archived_at__isnull=True)
                | Q(state=MembershipState.ACTIVE, role=Role.OWNER)
            )
            .select_related("organisation")
            .order_by("organisation__name", "organisation_id")
        )
        return paged(request, memberships, lambda row: show.organisation(row.organisation, row))

    def post(self, request):
        rate_limit("organisation_create", request.user, (10, 3600))
        org, actor = services.create_workspace(
            request.user, forms.validated(forms.OrganisationInput, request)
        )
        return Response(show.organisation(org, actor), status=201)


class ClaimView(PrivateResponseView):
    def post(self, request):
        rate_limit("organisation_claim", request.user, (15, 900))
        data = forms.validated(forms.AcceptInput, request)
        membership = services.claim_invitation(request.user, data["token"])
        return Response({"state": membership.state}, status=201)


class WorkspaceView(PrivateResponseView):
    def get(self, request, org_id):
        org, actor = workspace(request.user, org_id, allow_archived=True)
        return Response(show.organisation(org, actor))

    @transaction.atomic
    def patch(self, request, org_id):
        org, actor = workspace(request.user, org_id, lock=True)
        require_role(actor, *ADMIN_ROLES)
        data = forms.validated(forms.OrganisationInput, request, partial=True)
        if "manager_requirements" in data:
            require_role(actor, Role.OWNER)
        for field, value in data.items():
            setattr(org, field, value)
        services.save_unique(org.save, "That organisation slug is unavailable.")
        record(org, actor, "organisation_updated", org)
        return Response(show.organisation(org, actor))


class OwnershipView(PrivateResponseView):
    @transaction.atomic
    def post(self, request, org_id, action):
        org, actor = workspace(request.user, org_id, lock=True)
        require_role(actor, Role.OWNER)
        if action == "transfer":
            services.transfer(org, actor, forms.validated(forms.LinkInput, request)["member"])
        elif action == "archive":
            forms.validated(forms.Input, request)
            org.archived_at = timezone.now()
            org.save(update_fields=["archived_at", "updated_at"])
            record(org, actor, "organisation_archived", org)
        else:
            raise NotFound()
        return Response(status=204)


class MemberView(PrivateResponseView):
    def get(self, request, org_id, member_id=None):
        org, actor = workspace(request.user, org_id)
        rows = (
            scoped_members(org, actor)
            .select_related("user")
            .order_by("user__first_name", "user__last_name", "pk")
        )
        if member_id is not None:
            row = get_object_or_404(rows, pk=member_id)
            teams = scoped_teams(org, actor).filter(pk__in=team_ids(row))
            data = {**show.member(row, actor), "teams": list(teams.values("id", "name"))}
            if actor.role in ADMIN_ROLES or actor.pk == row.pk:
                data["job_roles"] = list(
                    org.job_roles.filter(pk__in=job_ids(row)).values("id", "name")
                )
            return Response(data)
        search = serializers.CharField(max_length=100, allow_blank=True).run_validation(
            request.query_params.get("q", "")
        )
        if search:
            rows = rows.filter(
                Q(user__first_name__icontains=search) | Q(user__last_name__icontains=search)
            )
        role = request.query_params.get("role")
        if role:
            rows = rows.filter(
                role=serializers.ChoiceField(choices=Role.choices).run_validation(role)
            )
        if team := param_id(request, "team"):
            get_object_or_404(scoped_teams(org, actor), pk=team)
            rows = rows.filter(team_memberships__team_id=team)
        return paged(request, rows, lambda row: show.member(row, actor))

    @transaction.atomic
    def patch(self, request, org_id, member_id):
        org, actor = workspace(request.user, org_id, lock=True)
        require_role(actor, *ADMIN_ROLES)
        member = get_object_or_404(active_members(org), pk=member_id)
        if member.pk == actor.pk:
            raise PermissionDenied("Use an authorized colleague to manage your role.")
        role = forms.validated(forms.MembershipInput, request)["role"]
        services.can_manage_membership(actor, member.role)
        services.can_manage_membership(actor, role)
        member.role = role
        member.save(update_fields=["role", "updated_at"])
        record(org, actor, "membership_role_changed", member)
        return Response(show.member(member, actor))

    @transaction.atomic
    def delete(self, request, org_id, member_id):
        org, actor = workspace(request.user, org_id, lock=True)
        require_role(actor, *ADMIN_ROLES)
        if member_id == actor.pk:
            raise PermissionDenied(
                "Self-removal is unavailable. Ask another authorized administrator."
            )
        services.remove_member(org, actor, get_object_or_404(org.memberships, pk=member_id))
        return Response(status=204)


class ActivateView(PrivateResponseView):
    @transaction.atomic
    def post(self, request, org_id, member_id):
        org, actor = workspace(request.user, org_id, lock=True)
        require_role(actor, *ADMIN_ROLES)
        forms.validated(forms.ActivateInput, request)
        member = get_object_or_404(org.memberships, pk=member_id)
        services.activate(org, actor, member)
        return Response(show.member(member, actor))


class InvitationView(PrivateResponseView):
    def get(self, request, org_id):
        org, actor = workspace(request.user, org_id)
        require_role(actor, *ADMIN_ROLES)
        rows = org.invitations.order_by("-created_at", "-pk")
        if actor.role != Role.OWNER:
            rows = rows.exclude(role=Role.ADMIN)
        return paged(request, rows, show.invitation)

    def post(self, request, org_id):
        rate_limit("organisation_invite", request.user, (30, 3600))
        with transaction.atomic():
            org, actor = workspace(request.user, org_id, lock=True)
            invite, token = services.issue_invitation(
                org, actor, forms.validated(forms.InvitationInput, request)
            )
        return Response({**show.invitation(invite), "token": token}, status=201)

    @transaction.atomic
    def delete(self, request, org_id, object_id):
        org, actor = workspace(request.user, org_id, lock=True)
        require_role(actor, *ADMIN_ROLES)
        services.revoke_invitation(org, actor, get_object_or_404(org.invitations, pk=object_id))
        return Response(status=204)


class GroupView(PrivateResponseView):
    group = "teams"

    def rows(self, org, actor):
        if self.group == "teams":
            teams = scoped_teams(org, actor)
            if actor.role in (*ADMIN_ROLES, Role.MANAGER):
                teams = teams.annotate(
                    active_count=Count("memberships", filter=Q(memberships__member__state="active"))
                )
                teams = teams.prefetch_related(
                    Prefetch(
                        "memberships",
                        queryset=TeamMembership.objects.filter(
                            member__state="active", member__role=Role.MANAGER
                        ).only("team", "member"),
                        to_attr="active_managers",
                    )
                )
            return teams
        rows = org.job_roles.all()
        return rows if actor.role in ADMIN_ROLES else rows.filter(pk__in=job_ids(actor))

    def output(self, row, actor):
        if self.group == "teams":
            return show.team(row, actor.role in (*ADMIN_ROLES, Role.MANAGER))
        return show.named(row)

    def get(self, request, org_id, object_id=None):
        org, actor = workspace(request.user, org_id)
        rows = self.rows(org, actor).order_by("name", "pk")
        if object_id is not None:
            return Response(self.output(get_object_or_404(rows, pk=object_id), actor))
        return paged(request, rows, lambda row: self.output(row, actor))

    def fields(self, request, **kwargs):
        return forms.validated(
            forms.TeamInput if self.group == "teams" else forms.NameInput, request, **kwargs
        )

    @transaction.atomic
    def post(self, request, org_id):
        org, actor = workspace(request.user, org_id, lock=True)
        require_role(actor, *ADMIN_ROLES)
        data = self.fields(request)
        row = services.save_unique(
            lambda: getattr(org, self.group).create(**data),
            "That name is already used in this workspace.",
        )
        record(org, actor, f"{self.group}_created", row)
        return Response(self.output(row, actor), status=201)

    @transaction.atomic
    def patch(self, request, org_id, object_id):
        org, actor = workspace(request.user, org_id, lock=True)
        require_role(actor, *ADMIN_ROLES)
        row = get_object_or_404(
            self.rows(org, actor).filter(archived_at__isnull=True), pk=object_id
        )
        for field, value in self.fields(request, partial=True).items():
            setattr(row, field, value)
        services.save_unique(row.save, "That name is already used in this workspace.")
        record(org, actor, f"{self.group}_updated", row)
        return Response(self.output(row, actor))

    @transaction.atomic
    def delete(self, request, org_id, object_id):
        org, actor = workspace(request.user, org_id, lock=True)
        require_role(actor, *ADMIN_ROLES)
        row = get_object_or_404(self.rows(org, actor), pk=object_id)
        if not row.archived_at:
            row.archived_at = timezone.now()
            row.save(update_fields=["archived_at", "updated_at"])
            record(org, actor, f"{self.group}_archived", row)
        return Response(status=204)


class GroupMembersView(GroupView):
    def get(self, request, org_id, object_id):
        org, actor = workspace(request.user, org_id)
        require_role(actor, *ADMIN_ROLES, Role.MANAGER) if self.group == "teams" else require_role(
            actor, *ADMIN_ROLES
        )
        group = get_object_or_404(self.rows(org, actor), pk=object_id)
        link = "team_memberships__team" if self.group == "teams" else "job_roles__job_role"
        rows = (
            active_members(org)
            .filter(**{link: group})
            .select_related("user")
            .order_by("user__first_name", "pk")
        )
        return paged(request, rows, lambda row: show.member(row, actor))

    @transaction.atomic
    def post(self, request, org_id, object_id):
        return self.change(
            request, org_id, object_id, forms.validated(forms.LinkInput, request)["member"], False
        )

    @transaction.atomic
    def delete(self, request, org_id, object_id, member_id):
        return self.change(request, org_id, object_id, member_id, True)

    def change(self, request, org_id, object_id, member_id, remove):
        org, actor = workspace(request.user, org_id, lock=True)
        require_role(actor, *ADMIN_ROLES)
        group = get_object_or_404(self.rows(org, actor), pk=object_id)
        change = services.manage_team_link if self.group == "teams" else services.manage_job_link
        change(org, actor, group, member_id, remove)
        return Response(status=204)


class RequirementView(PrivateResponseView):
    def get(self, request, org_id, object_id=None):
        org, actor = workspace(request.user, org_id)
        rows = visible_requirements(org, actor)
        if actor.role in ADMIN_ROLES:
            rows = org.requirements.select_related("skill", "team", "job_role")
        rows = rows.order_by("skill__name", "pk").prefetch_related(
            Prefetch("versions", queryset=RequirementVersion.objects.all()[:1], to_attr="current")
        )
        if object_id is not None:
            row = get_object_or_404(rows, pk=object_id)
            return Response(show.requirement(row))
        return paged(request, rows, show.requirement)

    @transaction.atomic
    def post(self, request, org_id):
        org, actor = workspace(request.user, org_id, lock=True)
        row = services.new_requirement(org, actor, forms.validated(forms.RequirementInput, request))
        return Response(show.requirement(row), status=201)

    @transaction.atomic
    def patch(self, request, org_id, object_id):
        org, actor = workspace(request.user, org_id, lock=True)
        row = get_object_or_404(visible_requirements(org, actor), pk=object_id)
        services.version_requirement(
            org, actor, row, forms.validated(forms.RequirementVersionInput, request)
        )
        return Response(show.requirement(row))

    @transaction.atomic
    def delete(self, request, org_id, object_id):
        org, actor = workspace(request.user, org_id, lock=True)
        row = get_object_or_404(visible_requirements(org, actor), pk=object_id)
        services.requirement_permission(org, actor, row.team_id)
        row.archived_at = timezone.now()
        row.save(update_fields=["archived_at", "updated_at"])
        record(org, actor, "requirement_archived", row)
        return Response(status=204)


class RequirementHistoryView(PrivateResponseView):
    def get(self, request, org_id, object_id):
        org, actor = workspace(request.user, org_id)
        rows = (
            org.requirements.all()
            if actor.role in ADMIN_ROLES
            else visible_requirements(org, actor)
        )
        return paged(request, get_object_or_404(rows, pk=object_id).versions.all(), show.version)


class GrantView(PrivateResponseView):
    def get(self, request, org_id):
        org, actor = workspace(request.user, org_id)
        shared = EvidenceGrant.objects.filter(member=actor, revoked_at__isnull=True)
        rows = (
            services.qualified_results(actor.user)
            .filter(
                Q(
                    attempt__assessment_version__assessment__skill_id__in=services.applicable_requirements(
                        org, actor
                    ).values("skill_id")
                )
                | Q(pk__in=shared.values("result_id"))
            )
            .select_related("attempt__assessment_version__assessment__skill")
        )
        grant_ids = dict(shared.values_list("result_id", "id"))
        return paged(
            request,
            rows,
            lambda row: {
                "id": row.pk,
                "grant": grant_ids.get(row.pk),
                "score": row.percentage,
                "skill": row.attempt.assessment_version.assessment.skill.name,
                "assessment": row.attempt.assessment_version.title,
                "completed_at": row.completed_at,
            },
        )

    @transaction.atomic
    def post(self, request, org_id):
        org, actor = workspace(request.user, org_id, lock=True)
        result = forms.validated(forms.EvidenceInput, request)["result"]
        if (
            actor.evidence_grants.filter(revoked_at__isnull=True).exclude(result_id=result).count()
            >= 100
        ):
            raise ValidationError("Withdraw an existing share before sharing another assessment.")
        grant = services.share_result(org, actor, result)
        return Response({"id": grant.pk}, status=201)

    @transaction.atomic
    def delete(self, request, org_id, object_id):
        org, actor = workspace(request.user, org_id, lock=True)
        grant = get_object_or_404(actor.evidence_grants, pk=object_id)
        if not grant.revoked_at:
            grant.revoked_at = timezone.now()
            grant.save(update_fields=["revoked_at", "updated_at"])
            record(org, actor, "evidence_withdrawn", grant)
        return Response(status=204)


class AssignmentView(PrivateResponseView):
    def get(self, request, org_id):
        org, actor = workspace(request.user, org_id)
        rows = visible_assignments(org, actor).order_by("-created_at", "-pk")
        if request.query_params.get("mine") == "true":
            rows = rows.filter(member=actor)
        pager = Pages()
        page = pager.paginate_queryset(rows, request)
        grants = grouped_grants({row.member_id for row in page})
        return pager.get_paginated_response(
            [
                assignment_output(
                    row, grants[row.member_id], include_material=row.member_id == actor.pk
                )
                for row in page
            ]
        )

    @transaction.atomic
    def post(self, request, org_id):
        org, actor = workspace(request.user, org_id, lock=True)
        row = services.new_assignment(org, actor, forms.validated(forms.AssignmentInput, request))
        return Response({"id": row.pk}, status=201)

    @transaction.atomic
    def patch(self, request, org_id, object_id):
        org, actor = workspace(request.user, org_id, lock=True)
        forms.validated(forms.Input, request)
        row = get_object_or_404(
            visible_assignments(org, actor).filter(member=actor, cancelled_at__isnull=True),
            pk=object_id,
        )
        if row.assessment_version_id:
            raise ValidationError(
                "Only a qualifying server-graded assessment shared by you can complete this assignment."
            )
        if not row.self_reported_at:
            row.self_reported_at = timezone.now()
            row.save(update_fields=["self_reported_at", "updated_at"])
            record(org, actor, "assignment_self_reported", row)
        return Response(status=204)

    @transaction.atomic
    def delete(self, request, org_id, object_id):
        org, actor = workspace(request.user, org_id, lock=True)
        require_role(actor, *ADMIN_ROLES, Role.MANAGER)
        rows = visible_assignments(org, actor)
        if actor.role == Role.MANAGER:
            rows = rows.filter(
                team_id__in=team_ids(actor), member__team_memberships__team_id=F("team_id")
            )
        row = get_object_or_404(rows, pk=object_id)
        if not row.cancelled_at:
            row.cancelled_at = timezone.now()
            row.save(update_fields=["cancelled_at", "updated_at"])
            record(org, actor, "assignment_cancelled", row)
        return Response(status=204)


class OptionsView(PrivateResponseView):
    def get(self, request, org_id):
        org, actor = workspace(request.user, org_id)
        require_role(actor, *ADMIN_ROLES, Role.MANAGER)
        skill = services.catalogue_skill(param_id(request, "skill"))
        forms_qs = services.standard_forms(skill.pk).filter(
            status=AssessmentVersion.Status.PUBLISHED
        )
        resources = Resource.objects.filter(
            active=True, verification=Resource.Verification.VERIFIED, topic__skill=skill
        )
        activities = ActivityTemplate.objects.filter(
            active=True, topic__skill=skill, resource__in=resources
        )
        return Response(
            {
                "topics": sorted(set().union(*(services.form_topics(form) for form in forms_qs))),
                "assessments": list(forms_qs.values("id", "title", "difficulty")[:100]),
                "activities": list(activities.values("id", "title")[:100]),
                "resources": list(resources.values("id", "title")[:100]),
            }
        )


class AnalyticsView(PrivateResponseView):
    def get(self, request, org_id, mode=None):
        org, actor = workspace(request.user, org_id)
        ids = [param_id(request, key) for key in ("team", "member", "requirement")]
        if request.query_params.get("mine") == "true":
            ids[1] = actor.pk
        summary, rows, assignment_rows = report(org, actor, *ids, detailed=True)
        if mode == "reports":
            mode = serializers.ChoiceField(choices=["competency", "assignments"]).run_validation(
                request.query_params.get("kind", "competency")
            )
            selected = assignment_rows if mode == "assignments" else rows
            return paged(request, selected, lambda row: row)
        if actor.role in ADMIN_ROLES and not any(ids):
            summary["activity"] = list(
                org.audit_events.order_by("-created_at", "-pk").values("event", "created_at")[:8]
            )
        return Response(summary)


class ExportView(PrivateResponseView):
    @transaction.atomic
    def post(self, request, org_id):
        org, actor = workspace(request.user, org_id, lock=True)
        require_role(actor, *ADMIN_ROLES, Role.MANAGER)
        mode = serializers.ChoiceField(choices=["competency", "assignments"]).run_validation(
            request.query_params.get("kind", "competency")
        )
        ids = [param_id(request, key) for key in ("team", "member", "requirement")]
        _, rows, assignments = report(org, actor, *ids, detailed=True)
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="stillskilled-{mode}.csv"'
        columns = (
            ("member_name", "skill_name", "kind", "state", "due_date", "completed_at")
            if mode == "assignments"
            else (
                "member_name",
                "skill",
                "version",
                "status",
                "observed_score",
                "observed_coverage",
                "observed_at",
            )
        )
        writer = csv.writer(response)
        writer.writerow(columns)
        writer.writerows(
            [csv_safe(row.get(key)) for key in columns]
            for row in (assignments if mode == "assignments" else rows)
        )
        record(org, actor, f"report_export_{mode}")
        return response
