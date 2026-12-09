from collections import Counter, defaultdict
from datetime import timedelta

from django.db.models import F, Prefetch, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from assessments.models import AssessmentResponse, AssessmentVersion

from .models import (
    Assignment,
    EvidenceGrant,
    MemberJobRole,
    RequirementVersion,
    Role,
    TeamMembership,
)
from .policy import ADMIN_ROLES, scoped_members, scoped_teams, team_ids
from .services import form_topics

STATUSES = {
    "met": "Requirement met",
    "below": "Below requirement",
    "outdated": "Evidence outdated",
    "insufficient": "Insufficient evidence",
    "not_shared": "Evidence not shared",
    "unavailable": "Assessment unavailable",
}
QUALIFYING = ("met", "below", "outdated")


def visible_requirements(org, actor):
    base = org.requirements.filter(
        archived_at__isnull=True, team__archived_at__isnull=True, job_role__archived_at__isnull=True
    ).select_related("skill", "team", "job_role")
    if actor.role in ADMIN_ROLES:
        return base
    scope = Q(team__isnull=True, job_role__isnull=True) | Q(team_id__in=team_ids(actor))
    if actor.role == Role.MEMBER:
        scope |= Q(job_role__memberships__member=actor)
    return base.filter(scope).distinct()


def visible_assignments(org, actor):
    rows = Assignment.objects.filter(
        member__organisation=org, member__state="active"
    ).select_related(
        "member",
        "member__user",
        "requirement_version__requirement__skill",
        "assessment_version",
        "activity__resource",
        "resource",
        "team",
    )
    if actor.role in ADMIN_ROLES:
        return rows
    scope = Q(member=actor)
    if actor.role == Role.MANAGER:
        scope |= Q(team_id__in=team_ids(actor), member__team_memberships__team_id=F("team_id"))
    return rows.filter(scope).distinct()


def active_grants(members):
    return (
        EvidenceGrant.objects.filter(
            member_id__in=members,
            revoked_at__isnull=True,
            result__attempt__user_id=F("member__user_id"),
            result__attempt__status="completed",
            result__attempt__assessment_version__published_at__isnull=False,
        )
        .select_related("result__attempt__assessment_version__assessment")
        .order_by("-result__completed_at", "-result_id")
    )


def assignment_output(row, grants, *, include_material=False):
    skill = row.requirement_version.requirement.skill
    link, title = "/skills", skill.name
    if row.resource_id:
        link, title = "/learning", row.resource.title
    if row.activity_id:
        link, title = "/learning", row.activity.title
    completion = None
    if row.assessment_version_id:
        title = row.assessment_version.title
        if row.assessment_version.status == AssessmentVersion.Status.PUBLISHED:
            link = f"/assessments/{row.assessment_version.assessment_id}"
        else:
            link = "/assessments"
        completion = next(
            (
                grant.result
                for grant in grants
                if grant.result.attempt.assessment_version_id == row.assessment_version_id
                and grant.result.attempt.started_at >= row.created_at
            ),
            None,
        )
    material = {}
    if include_material and not row.cancelled_at:
        if row.resource_id and row.resource.active and row.resource.verification == "verified":
            material = {"resource_url": row.resource.url, "instructions": row.resource.description}
        if (
            row.activity_id
            and row.activity.active
            and row.activity.resource_id
            and row.activity.resource.active
            and row.activity.resource.verification == "verified"
        ):
            material = {
                "instructions": row.activity.instructions,
                "completion_criteria": row.activity.completion,
                "resource_url": row.activity.resource.url,
            }
    if row.cancelled_at:
        state, completed_at = "cancelled", None
    elif completion:
        state, completed_at = "graded", completion.completed_at
    elif row.self_reported_at:
        state, completed_at = "self_reported", row.self_reported_at
    else:
        state, completed_at = "open", None
    return {
        "id": row.pk,
        "member": row.member_id,
        "member_name": row.member.user.get_full_name(),
        "requirement": row.requirement_version.requirement_id,
        "requirement_version": row.requirement_version.number,
        "team": row.team_id,
        "kind": row.kind,
        "target": title,
        "link": link,
        "skill": skill.pk,
        "skill_name": skill.name,
        "note": row.note,
        "due_date": row.due_date,
        "created_at": row.created_at,
        "state": state,
        "completed_at": completed_at,
        **material,
    }


def grouped_grants(member_ids, skill_ids=None):
    grants = active_grants(member_ids)
    if skill_ids is not None:
        grants = grants.filter(
            result__attempt__assessment_version__assessment__skill_id__in=skill_ids
        )
    grouped = defaultdict(list)
    for grant in grants:
        grouped[grant.member_id].append(grant)
    return grouped


def coverage(form, required_topics, answered):
    questions = form.snapshot.get("questions", [])
    if required_topics:
        observed = {
            question.get("topic", "").strip().casefold()
            for question in questions
            if question["id"] in answered
        }
        return 100 * len(set(required_topics) & observed) // len(required_topics)
    return 100 * sum(q["id"] in answered for q in questions) // len(questions) if questions else 0


def evaluate(version, forms, grants, answered, now):
    published = any(form.status == AssessmentVersion.Status.PUBLISHED for form in forms)
    scope = set(version.topics)
    candidates = [
        grant.result
        for grant in grants
        if (form := grant.result.attempt.assessment_version).difficulty == version.difficulty
        and scope <= form_topics(form)
    ]
    measurements = [
        (
            result,
            coverage(
                result.attempt.assessment_version, version.topics, answered[result.attempt_id]
            ),
        )
        for result in candidates
    ]
    qualified = next((item for item in measurements if item[1] >= version.minimum_coverage), None)
    if qualified:
        result, observed = qualified
        due = result.completed_at + timedelta(days=version.reassess_days)
        if result.completed_at < now - timedelta(days=version.maximum_age_days):
            status, explanation = (
                "outdated",
                "The most recent qualifying observation exceeds the evidence age limit.",
            )
        elif result.percentage >= version.minimum_score:
            status, explanation = (
                "met",
                "The observed standard-assessment score meets this version's threshold.",
            )
        else:
            status, explanation = (
                "below",
                "The observed standard-assessment score is below this version's threshold.",
            )
        return {
            "status": status,
            "explanation": explanation,
            "observed_score": result.percentage,
            "observed_coverage": observed,
            "observed_at": result.completed_at,
            "reassess_at": due,
            "assessment": result.attempt.assessment_version.title,
            "assessment_version": result.attempt.assessment_version.version,
        }
    if not published or not any(
        form.status == AssessmentVersion.Status.PUBLISHED and scope <= form_topics(form)
        for form in forms
    ):
        status, explanation = (
            "unavailable",
            "No published standard form currently covers this skill, difficulty and scope.",
        )
    elif not grants:
        status, explanation = (
            "not_shared",
            "No assessment observation for this skill is currently shared here.",
        )
    else:
        status, explanation = (
            "insufficient",
            "The shared observations do not meet the difficulty, topic or coverage rules.",
        )
    return {"status": status, "explanation": explanation}


def metrics(rows):
    counts = Counter(row["status"] for row in rows)
    qualifying = sum(counts[status] for status in QUALIFYING)
    return {
        "pairs": len(rows),
        "qualifying": qualifying,
        "current_qualifying": counts["met"] + counts["below"],
        "statuses": {status: counts[status] for status in STATUSES},
    }


def report(org, actor, team_id=None, member_id=None, requirement_id=None, *, detailed=False):
    teams = scoped_teams(org, actor).filter(archived_at__isnull=True)
    selected_team = get_object_or_404(teams, pk=team_id) if team_id else None
    people = scoped_members(org, actor).filter(state="active").select_related("user")
    if selected_team:
        people = people.filter(team_memberships__team=selected_team)
    if member_id:
        people = people.filter(pk=get_object_or_404(people, pk=member_id).pk)
    requirements = visible_requirements(org, actor)
    if requirement_id:
        requirements = requirements.filter(pk=get_object_or_404(requirements, pk=requirement_id).pk)
    if selected_team:
        requirements = requirements.filter(Q(team=selected_team) | Q(team__isnull=True))
    requirements = list(
        requirements.order_by("pk").prefetch_related(
            Prefetch("versions", queryset=RequirementVersion.objects.all()[:1], to_attr="current")
        )[:501]
    )
    if len(requirements) > 500:
        raise ValidationError("Choose a team or requirement to narrow this report.")
    people = list(people.order_by("pk")[:501])
    if len(people) > 500:
        raise ValidationError("Choose a team or member to narrow this report.")
    person_ids = [person.pk for person in people]
    team_links = defaultdict(set)
    for member, team in TeamMembership.objects.filter(
        member_id__in=person_ids, team__organisation=org, team__archived_at__isnull=True
    ).values_list("member_id", "team_id"):
        team_links[member].add(team)
    jobs = defaultdict(set)
    for member, job in MemberJobRole.objects.filter(
        member_id__in=person_ids, job_role__organisation=org, job_role__archived_at__isnull=True
    ).values_list("member_id", "job_role_id"):
        jobs[member].add(job)

    pairs = []
    for person in people:
        for requirement in requirements:
            if requirement.team_id and requirement.team_id not in team_links[person.pk]:
                continue
            if requirement.job_role_id and requirement.job_role_id not in jobs[person.pk]:
                continue
            pairs.append((person, requirement, requirement.current[0]))
            if len(pairs) > 10000:
                raise ValidationError("Choose a team, member or requirement to narrow this report.")

    skill_ids = {requirement.skill_id for _, requirement, _ in pairs}
    by_member_skill = defaultdict(list)
    for group in grouped_grants(person_ids, skill_ids).values():
        for grant in group:
            by_member_skill[
                (grant.member_id, grant.result.attempt.assessment_version.assessment.skill_id)
            ].append(grant)
    attempt_ids = {grant.result.attempt_id for rows in by_member_skill.values() for grant in rows}
    answered = defaultdict(set)
    for attempt, question in (
        AssessmentResponse.objects.filter(
            attempt_id__in=attempt_ids, answer__isnull=False, awarded_marks__isnull=False
        )
        .exclude(answer=None)
        .values_list("attempt_id", "question_version_id")
    ):
        answered[attempt].add(question)
    form_index = defaultdict(list)
    for form in standard_forms_for_skills(skill_ids):
        form_index[(form.assessment.skill_id, form.difficulty)].append(form)

    now = timezone.now()
    rows, by_team = [], defaultdict(list)
    for person, requirement, version in pairs:
        outcome = evaluate(
            version,
            form_index[(requirement.skill_id, version.difficulty)],
            by_member_skill[(person.pk, requirement.skill_id)],
            answered,
            now,
        )
        row = {
            "member": person.pk,
            "member_name": person.user.get_full_name(),
            "requirement": requirement.pk,
            "version": version.number,
            "skill": requirement.skill.name,
            **outcome,
        }
        rows.append(row)
        for team in team_links[person.pk]:
            if not requirement.team_id or requirement.team_id == team:
                by_team[team].append(row)

    assignments = visible_assignments(org, actor).filter(member_id__in=person_ids)
    if selected_team:
        assignments = assignments.filter(team=selected_team)
    if requirement_id:
        assignments = assignments.filter(requirement_version__requirement_id=requirement_id)
    assignments = list(assignments.order_by("pk")[:10001])
    if len(assignments) > 10000:
        raise ValidationError("Choose a narrower scope for assignment reporting.")
    assignment_grants = grouped_grants(person_ids)
    assignment_rows = [
        assignment_output(assignment, assignment_grants[assignment.member_id])
        for assignment in assignments
    ]
    upcoming = [
        row
        for row in rows
        if row.get("reassess_at") and now <= row["reassess_at"] <= now + timedelta(days=30)
    ]
    upcoming.sort(key=lambda row: row["reassess_at"])
    scope_teams = list(teams.filter(pk=selected_team.pk) if selected_team else teams[:501])
    if len(scope_teams) > 500:
        raise ValidationError("Choose a team to narrow this report.")
    summary = {
        "active_members": len(people),
        "teams": len(scope_teams),
        "requirements": len(requirements),
        "coverage": metrics(rows),
        "assignments": sum(row["state"] != "cancelled" for row in assignment_rows),
        "completed_assignments": sum(
            row["state"] in ("graded", "self_reported") for row in assignment_rows
        ),
        "upcoming_reassessments": len(upcoming),
        "upcoming": upcoming[:10],
        "team_coverage": [
            {"id": team.pk, "name": team.name, **metrics(by_team[team.pk])} for team in scope_teams
        ],
        "review": [row for row in rows if row["status"] != "met"][:10],
    }
    if detailed:
        return summary, rows, assignment_rows
    return summary


def standard_forms_for_skills(skill_ids):
    return AssessmentVersion.objects.filter(
        assessment__skill_id__in=skill_ids, published_at__isnull=False
    ).select_related("assessment")


def csv_safe(value):
    if value is None:
        return ""
    text = str(value)
    if text.startswith(("\t", "\r", "\n")) or text.lstrip().startswith(
        ("=", "+", "-", "@", "＝", "＋", "－", "＠")
    ):
        return "'" + text
    return text
