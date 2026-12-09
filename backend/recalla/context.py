import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import timedelta

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from assessments.adaptive_models import AdaptiveAttempt
from assessments.models import AssessmentAttempt, AssessmentItem, AssessmentResponse
from assessments.selectors import results_for, schedules_for
from learning.engine import local_day, preferences, recommend
from learning.models import Item, validate_resource_url
from practice.selectors import owned_logs
from retention.engine import evaluate
from retention.models import RetentionConfiguration
from retention.selectors import tracks_with_availability
from skills.selectors import owned_skills

MAX_CONTEXT_SKILLS = 4
INTENTS = ("recall", "progress", "plan", "challenge", "explain", "review", "assessment")


@dataclass
class Context:
    facts: list = field(default_factory=list)
    references: list = field(default_factory=list)
    cloud: dict = field(default_factory=dict)
    review: list = field(default_factory=list)
    skill: str = ""
    intent: str = "explain"

    def fact(self, kind, text):
        if len(self.facts) < 16:
            self.facts.append({"kind": kind, "text": text})

    def link(self, label, href, *, external=False):
        if len(self.references) >= 8 or any(row["href"] == href for row in self.references):
            return
        if external:
            try:
                validate_resource_url(href)
            except (DjangoValidationError, ValueError):
                return
        self.references.append({"label": label, "href": href, "external": external})


def standard_results(user):
    return (
        results_for(user)
        .filter(
            attempt__status=AssessmentAttempt.Status.COMPLETED,
        )
        .select_related(None)
        .select_related("attempt__assessment_version")
        .only(
            "attempt_id",
            "percentage",
            "total_marks",
            "maximum_marks",
            "attempt__user_skill_id",
            "attempt__assessment_version_id",
            "attempt__assessment_version__title",
            "attempt__assessment_version__difficulty",
        )
    )


def adaptive_results(user):
    return AdaptiveAttempt.objects.filter(
        user_skill__in=owned_skills(user),
        status=AdaptiveAttempt.Status.COMPLETED,
    )


def formal_assessment_active(user, now=None):
    now = now or timezone.now()
    return (
        AssessmentAttempt.objects.filter(
            user=user, status="in_progress", expires_at__gt=now
        ).exists()
        or AdaptiveAttempt.objects.filter(
            user_skill__user=user,
            status="in_progress",
            expires_at__gt=now,
        ).exists()
    )


def resolve_scope(user, payload):
    """Resolve only IDs and membership before fetching any observation."""
    track_id = payload.get("user_skill")
    tracks = owned_skills(user)
    reference = payload.get("assessment")
    if reference:
        if reference["type"] == "standard":
            result = get_object_or_404(standard_results(user), attempt_id=reference["id"])
            assessed_track = result.attempt.user_skill_id
        else:
            result = get_object_or_404(
                adaptive_results(user).only("user_skill"),
                pk=reference["id"],
            )
            assessed_track = result.user_skill_id
        if track_id and track_id != assessed_track:
            raise ValidationError({"assessment": "Choose an assessment for the selected skill."})
        track_id = assessed_track
    if track_id:
        get_object_or_404(tracks.only("pk"), pk=track_id)
        return track_id
    return None


def choose_tracks(user, payload, track_id):
    tracks = tracks_with_availability(owned_skills(user))
    if track_id:
        return list(tracks.filter(pk=track_id))
    active = list(tracks.filter(is_archived=False).order_by("skill__normalized_name", "pk")[:60])
    prompt = payload["text"].casefold()
    matching = [
        track
        for track in active
        if len(track.skill.normalized_name) >= 2
        and re.search(r"(?<!\w)" + re.escape(track.skill.normalized_name) + r"(?!\w)", prompt)
    ]
    if payload["intent"] == "explain":
        return matching[:MAX_CONTEXT_SKILLS]
    return (matching or active)[:MAX_CONTEXT_SKILLS]


def standard_topics(result):
    answered = dict(
        AssessmentResponse.objects.filter(
            attempt_id=result.attempt_id,
            answer__isnull=False,
        ).values_list("question_version_id", "awarded_marks")
    )
    totals = defaultdict(Counter)
    rows = AssessmentItem.objects.filter(
        assessment_version_id=result.attempt.assessment_version_id,
    ).values_list(
        "question_version_id",
        "question_version__topic",
        "question_version__practice_topic",
        "question_version__marks",
    )
    for identity, topic, practice, marks in rows:
        counts = totals[topic or practice]
        counts["assigned"] += 1
        if identity in answered:
            counts["answered"] += 1
            counts["review"] += (answered[identity] or 0) < marks
    return totals


def assessment_facts(context, user, ids, reference):
    standard = standard_results(user).filter(attempt__user_skill_id__in=ids)
    adaptive = adaptive_results(user).filter(user_skill_id__in=ids)
    if reference:
        standard = (
            standard.filter(attempt_id=reference["id"])
            if reference["type"] == "standard"
            else standard.none()
        )
        adaptive = (
            adaptive.filter(pk=reference["id"])
            if reference["type"] == "adaptive"
            else adaptive.none()
        )
    seen = set()
    for result in standard[:6]:
        if result.attempt.user_skill_id in seen:
            continue
        seen.add(result.attempt.user_skill_id)
        version = result.attempt.assessment_version
        topics = standard_topics(result)
        coverage = ", ".join(
            f"{name} ({count['answered']}/{count['assigned']} answered)"
            for name, count in list(topics.items())[:5]
        )
        context.fact(
            "Standard assessment",
            f"{version.title} · {result.percentage}% ({result.total_marks}/{result.maximum_marks} marks) · "
            f"{version.difficulty} form. " + (f"Topic coverage: {coverage}." if coverage else ""),
        )
        context.review.extend(name for name, count in topics.items() if count["review"])
        context.link(
            "Standard assessment result", f"/assessments/attempts/{result.attempt_id}/result/"
        )
    seen = set()
    for attempt in adaptive.only("skill_name", "user_skill", "result")[:6]:
        if attempt.user_skill_id in seen:
            continue
        seen.add(attempt.user_skill_id)
        row = attempt.result
        topics = row["topic_coverage"]
        coverage = ", ".join(
            f"{topic['topic']} ({topic['answered']}/{topic['assigned']})" for topic in topics[:5]
        )
        distribution = ", ".join(
            f"{count} {level}" for level, count in row["difficulty_distribution"].items()
        )
        context.fact(
            "Adaptive observation",
            f"{attempt.skill_name} · {row['observed_percentage']}% on this sequence, "
            f"{row['answered']} of {row['assigned']} answered. Assigned difficulty: {distribution}. "
            f"Topics (answered/assigned): {coverage}.",
        )
        context.review.extend(topic["topic"] for topic in topics if topic["review_suggested"])
        context.link("Adaptive assessment result", f"/assessments/adaptive/{attempt.pk}")
    if not context.facts:
        context.fact(
            "Assessment evidence", "There are no completed results for the selected scope."
        )
    context.review[:] = list(dict.fromkeys(context.review))[:6]
    if context.review:
        context.fact(
            "Review suggested",
            ", ".join(context.review) + ". These observations reflect the assigned questions.",
        )


def practice_and_progress(context, user, tracks, now):
    ids = [track.pk for track in tracks]
    practice = {
        row["user_skill_id"]: row
        for row in owned_logs(user)
        .filter(
            user_skill_id__in=ids,
            practised_at__range=(now - timedelta(days=30), now),
        )
        .order_by()
        .values("user_skill_id")
        .annotate(sessions=Count("pk"), minutes=Sum("duration_minutes"))
    }
    for track in tracks:
        row = practice.get(track.pk, {"sessions": 0, "minutes": 0})
        context.fact(
            "Recorded practice",
            f"{track.skill.name} · {row['sessions']} sessions and {row['minutes']} minutes in the past 30 days.",
        )
        if track.proficiency:
            context.fact(
                "Self-reported proficiency",
                f"{track.skill.name} · {track.get_proficiency_display()}.",
            )
    config = RetentionConfiguration.objects.first()
    if config:
        for entry in evaluate(tracks, config, now):
            if entry["index"] is not None:
                context.fact(
                    "Experimental retention",
                    f"{entry['skill_name']} · {entry['risk']} risk band. This is a model estimate.",
                )
    schedule = (
        schedules_for(user).filter(user_skill_id__in=ids, recommended_for__isnull=False).first()
    )
    if schedule:
        context.fact(
            "Reassessment schedule",
            f"{schedule.user_skill.skill.name} · {schedule.recommended_for.isoformat()}.",
        )
    context.link("Open progress analytics", "/analytics")
    context.link("Open practice history", "/practice")


def learning_facts(context, user, tracks, now, *, include_plan):
    pref = preferences(user)
    targets = [track.pk for track in tracks]
    plan = []
    if include_plan:
        day = local_day(pref, now)
        plan = list(
            Item.objects.filter(
                plan__user=user,
                plan__day__range=(day, day + timedelta(days=6)),
                user_skill_id__in=targets,
                state__in=("planned", "in_progress"),
            )
            .order_by("plan__day", "pk")
            .values_list("plan__day", "recommendation__title", "minutes")[:3]
        )
        context.fact(
            "Learning preference",
            f"{pref.daily_minutes} minutes per day and {pref.practice_minutes} minutes per practice session.",
        )
        if pref.pk:
            goal_dates = list(
                pref.goals.filter(
                    user_skill_id__in=targets,
                    target_date__isnull=False,
                ).values_list("target_date", flat=True)[:3]
            )
            if goal_dates:
                context.fact("Goal dates", ", ".join(day.isoformat() for day in goal_dates) + ".")
        for date, title, minutes in plan:
            context.fact("Scheduled learning", f"{date.isoformat()} · {title} ({minutes} min).")
    if not pref.enabled:
        context.fact("Learning preference", "Personalized learning recommendations are disabled.")
    if include_plan and not plan:
        context.fact("Learning plan", "There are no upcoming activities for the selected scope.")
    rows = []
    if pref.enabled:
        rows = recommend(user, pref, now, track_id=targets[0] if len(targets) == 1 else None)
        rows = [row for row in rows if row["user_skill"] in targets]
        for row in rows[: 3 if include_plan else 2]:
            context.fact("Rule-based recommendation", f"{row['title']} ({row['minutes']} min).")
        for row in [row for row in rows if row["type"] == "resource"][:2]:
            context.link(row["title"], row["url"], external=True)
    context.link("Open Learning Plan", "/learning")
    return [row["topic"] for row in rows if row["topic"]][:4]


def retrieve(user, payload):
    now = timezone.now()
    intent = payload["intent"]
    context = Context(intent=intent)
    track_id = resolve_scope(user, payload)
    if not payload["personal_context"]:
        context.fact("Context setting", "Personal context is off for this message.")
        return context
    tracks = choose_tracks(user, payload, track_id)
    if not tracks and intent == "explain":
        return context
    if not tracks:
        context.fact(
            "Workspace",
            "There are no tracked skills in this scope. Add a skill to use personalized guidance.",
        )
        context.link("Open My Skills", "/skills")
        return context
    ids = [track.pk for track in tracks]
    skill = tracks[0]
    context.skill = skill.skill.name if len(tracks) == 1 else ""
    if len(tracks) == 1:
        context.link(f"Open {context.skill}", f"/skills/{skill.pk}")
    if intent in ("assessment", "review", "recall", "progress", "plan"):
        assessment_facts(context, user, ids, payload.get("assessment"))
    if intent == "progress":
        practice_and_progress(context, user, tracks, now)
    topics = (
        learning_facts(context, user, tracks, now, include_plan=intent == "plan")
        if intent
        in (
            "plan",
            "review",
            "recall",
            "challenge",
        )
        else []
    )
    # Only catalogue context crosses the provider boundary. Numeric facts and personal records
    # are attached to the reply by Django, independently of the generated text.
    names = [track.skill.name for track in tracks if track.skill.source == "system"]
    context.cloud = {
        "catalogue_skills": names[:3],
        "review_topics": [topic[:80] for topic in dict.fromkeys([*context.review, *topics])][:4]
        if names
        else [],
        "study_minutes": preferences(user).daily_minutes if intent == "plan" else None,
    }
    return context
