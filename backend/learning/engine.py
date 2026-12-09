import re
from collections import defaultdict
from datetime import timedelta
from types import MappingProxyType
from zoneinfo import ZoneInfo

from django.db.models import F, OuterRef, Subquery, Window
from django.db.models.functions import RowNumber
from django.utils import timezone
from django.utils.text import slugify

from assessments.adaptive_models import AdaptiveAttempt
from assessments.models import (
    AssessmentAttempt,
    AssessmentResponse,
    AssessmentSchedule,
    AssessmentVersion,
)
from practice.models import PracticeLog
from retention.calculation import classify, elapsed_days, estimate
from retention.models import RetentionConfiguration
from retention.selectors import active_tracks as active_retention_tracks
from retention.selectors import observations, suitable_observations
from skills.models import UserSkill

from .models import ActivityTemplate, Event, Format, Item, Preference, Prerequisite, Resource

POLICY = "learning-v1"
WEIGHTS = MappingProxyType(
    {
        "assessment": 26,
        "schedule": 23,
        "goal": 16,
        "prerequisite": 12,
        "practice": 8,
        "retention": 6,
        "format": 4,
        "difficulty": 3,
        "duration": 2,
    }
)
MAX_SKILLS = 100
STALE_DAYS = 90
ADAPTIVE_TOPIC_POLICY = "adaptive-topic-v1"


def local_day(preference, now=None):
    return (now or timezone.now()).astimezone(ZoneInfo(preference.timezone)).date()


def preferences(user):
    return Preference.objects.filter(user=user).first() or Preference(user=user)


def active_tracks(user, track_id=None):
    rows = (
        active_retention_tracks()
        .filter(user=user, skill__is_active=True, skill__category__is_active=True)
        .select_related("skill")
    )
    if track_id is not None:
        rows = rows.filter(pk=track_id)
    return list(rows.order_by("-added_at", "-pk")[:MAX_SKILLS])


def topic_evidence(tracks, now):
    results = defaultdict(dict)
    attempts = list(
        AssessmentAttempt.objects.filter(
            user_skill_id__in=[track.pk for track in tracks],
            status=AssessmentAttempt.Status.COMPLETED,
            result__completed_at__lte=now,
            user_id=F("user_skill__user_id"),
            assessment_version__assessment__skill_id=F("user_skill__skill_id"),
        )
        .select_related("assessment_version", "result")
        .annotate(
            recency=Window(
                expression=RowNumber(),
                partition_by=[F("user_skill_id")],
                order_by=[F("result__completed_at").desc(), F("pk").desc()],
            ),
        )
        .filter(recency__lte=3)
        .order_by("-result__completed_at", "-pk")
    )
    marks = {}
    responses = AssessmentResponse.objects.filter(attempt__in=attempts, answer__isnull=False)
    for attempt, version, awarded in responses.values_list(
        "attempt_id", "question_version_id", "awarded_marks"
    ):
        marks[attempt, version] = awarded
    for attempt in attempts:
        version = attempt.assessment_version
        observed = defaultdict(list)
        for question in version.snapshot.get("questions", []):
            name = question.get("topic") or question.get("practice_topic") or ""
            if name:
                observed[slugify(name)].append(
                    (name, question, marks.get((attempt.pk, question["id"])))
                )
        for key, questions in observed.items():
            if key in results[attempt.user_skill_id]:
                continue
            graded = [awarded for _, _, awarded in questions if awarded is not None]
            maximum = sum(question["marks"] for _, question, _ in questions)
            achieved = sum(graded)
            stale = (now - attempt.result.completed_at).days >= STALE_DAYS
            if stale:
                status = "stale"
            elif not graded:
                status = "insufficient"
            elif len(graded) == len(questions) and achieved == maximum:
                status = "demonstrated"
            elif any(
                awarded is not None and 0 < awarded < question["marks"]
                for _, question, awarded in questions
            ):
                status = "partial"
            elif any(awarded == 0 for awarded in graded):
                status = "review_suggested"
            else:
                status = "insufficient"
            results[attempt.user_skill_id][key] = {
                "topic": questions[0][0],
                "topic_id": key,
                "assessment_version": version.pk,
                "assessment_version_number": version.version,
                "result": attempt.result.pk,
                "difficulty": version.difficulty,
                "assessed_at": attempt.result.completed_at.isoformat(),
                "objectives": sorted(
                    {
                        question["learning_objective"]
                        for _, question, _ in questions
                        if question.get("learning_objective")
                    }
                ),
                "question_count": len(questions),
                "answered_count": len(graded),
                "available_marks": maximum,
                "achieved_marks": achieved,
                "status": status,
                "limitations": (
                    "Limited assessment evidence from one question. A review is a suggestion."
                    if len(graded) <= 1
                    else "One assessment form. Coverage and repeated exposure may limit interpretation."
                ),
            }
    return results, {attempt.user_skill_id for attempt in attempts}


def adaptive_topic_observations(ids, now):
    latest = (
        AdaptiveAttempt.objects.filter(
            user_skill_id__in=ids,
            status=AdaptiveAttempt.Status.COMPLETED,
            finished_at__gt=now - timedelta(days=STALE_DAYS),
            finished_at__lte=now,
        )
        .annotate(
            recency=Window(
                expression=RowNumber(),
                partition_by=[F("user_skill_id")],
                order_by=[F("finished_at").desc(), F("pk").desc()],
            )
        )
        .filter(recency=1)
        .values_list("user_skill_id", "pk", "result")
    )
    return {
        track_id: {
            slugify(topic["topic"]): {
                **topic,
                "attempt": attempt_id,
                "topic_id": slugify(topic["topic"]),
                "policy": ADAPTIVE_TOPIC_POLICY,
            }
            for topic in result["topic_coverage"]
            if topic["review_suggested"]
        }
        for track_id, attempt_id, result in latest
    }


def tokens(value):
    return set(re.findall(r"[a-z0-9]{3,}", value.casefold()))


def rank(factors, adjustment=0):
    return max(
        0,
        min(
            100,
            round(sum(WEIGHTS[key] * value for key, (value, _) in factors.items()) + adjustment),
        ),
    )


def retention_risks(ids, now):
    config = RetentionConfiguration.objects.first()
    if not config or not ids:
        return {}
    thresholds = config.parameters()
    risks = {}
    rows = (
        suitable_observations(observations(ids, now), thresholds["min_coverage"])
        .annotate(
            latest=Window(
                expression=RowNumber(),
                partition_by=[F("user_skill_id")],
                order_by=[F("measured_at").desc(), F("pk").desc()],
            ),
        )
        .filter(latest=1)
    )
    for evidence in rows:
        value = estimate(elapsed_days(evidence.measured_at, now), thresholds["half_life_days"])
        risks[evidence.user_skill_id] = classify(
            value,
            thresholds["low_threshold"],
            thresholds["moderate_threshold"],
            thresholds["high_threshold"],
        )
    return risks


def recommend(user, preference, now=None, track_id=None):
    now = now or timezone.now()
    today = local_day(preference, now)
    tracks = active_tracks(user, track_id)
    if not preference.enabled or not tracks:
        return []
    ids = [track.pk for track in tracks]
    catalogue = {track.skill_id: track for track in tracks}
    goals = {goal.user_skill_id: goal for goal in preference.goals.all()} if preference.pk else {}
    evidence, assessed = topic_evidence(tracks, now)
    adaptive_topics = adaptive_topic_observations(ids, now)
    logs = PracticeLog.objects.filter(user_skill_id=OuterRef("pk"), practised_at__lte=now)
    practice = dict(
        UserSkill.objects.filter(pk__in=ids)
        .annotate(
            last=Subquery(logs.order_by("-practised_at", "-pk").values("practised_at")[:1]),
        )
        .values_list("pk", "last")
    )
    schedules = dict(
        AssessmentSchedule.objects.filter(
            user_skill_id__in=ids,
            status=AssessmentSchedule.Status.SCHEDULED,
        ).values_list("user_skill_id", "recommended_for")
    )
    risks = retention_risks(ids, now)
    feedback = Event.objects.filter(item__plan__user=user, action="feedback")
    if preference.feedback_reset_at:
        feedback = feedback.filter(created_at__gt=preference.feedback_reset_at)
    signals = {}
    for key, choice, fmt in feedback.order_by("-created_at", "-pk").values_list(
        "item__key",
        "value",
        "item__recommendation__format",
    )[:200]:
        signals.setdefault(key, (choice, fmt))
    format_dislikes = {fmt for choice, fmt in signals.values() if choice == Event.Feedback.FORMAT}
    completed = set(
        Item.objects.filter(
            plan__user=user,
            state=Item.State.COMPLETED,
            completed_at__gte=now - timedelta(days=30),
        )
        .order_by("-completed_at")
        .values_list("key", flat=True)[:500]
    )
    available = {}
    for row in (
        AssessmentVersion.objects.filter(
            status=AssessmentVersion.Status.PUBLISHED,
            assessment__skill_id__in=catalogue,
        )
        .order_by("assessment__skill_id", "duration_minutes", "pk")
        .values(
            "assessment_id",
            "assessment__skill_id",
            "title",
            "difficulty",
            "duration_minutes",
        )
    ):
        available.setdefault(row["assessment__skill_id"], []).append(row)
    foundations = {}
    targeted = {track.skill_id for track in tracks if track.pk in goals or track.objective}
    for edge in (
        Prerequisite.objects.filter(skill_id__in=targeted, requires_skill_id__in=catalogue)
        .select_related(
            "topic",
            "requires_topic",
        )
        .order_by("optional", "pk")
    ):
        key = (edge.requires_skill_id, edge.requires_topic.slug if edge.requires_topic else "")
        foundations.setdefault(key, (0.5 if edge.optional else 1, edge.reason))
    output = []

    def candidate(track, slug, title, kind, fmt, topic, difficulty, minutes, objective, **details):
        key = f"{track.pk}:{slug}"
        if key in completed and kind != "reassessment":
            return
        goal = goals.get(track.pk)
        observed = evidence.get(track.pk, {}).get(slugify(topic))
        adaptive = adaptive_topics.get(track.pk, {}).get(slugify(topic)) if not observed else None
        factors = {}
        if observed and observed["status"] in ("review_suggested", "partial"):
            factors["assessment"] = (
                0.65 if observed["answered_count"] == 1 else 1,
                f"Recent grading on {topic} suggests a review.",
            )
        if kind == "review" and observed and observed["status"] == "stale":
            factors["assessment"] = (
                0.25,
                f"Your last assessed evidence on {topic} is older than 90 days.",
            )
        if adaptive:
            factors["assessment"] = (
                0.65,
                f"Your recent adaptive attempt suggests reviewing {topic}.",
            )
        if kind == "reassessment":
            due = schedules[track.pk]
            factors["schedule"] = (
                1 if due <= today else 0.7,
                f"Your reassessment is scheduled for {due.isoformat()}.",
            )
        goal_text = (goal.objective if goal else "") or track.objective
        matched = bool(tokens(goal_text) & tokens(f"{topic} {objective} {title}"))
        if goal or goal_text:
            score = (
                1
                if matched
                or (goal and goal.target_date and 0 <= (goal.target_date - today).days <= 14)
                else 0.6
            )
            factors["goal"] = (
                score,
                "This supports your learning goal."
                if matched
                else "You selected this skill as a learning goal.",
            )
        foundation = foundations.get((track.skill_id, slugify(topic))) or foundations.get(
            (track.skill_id, "")
        )
        if foundation and kind not in ("initial_assessment", "reassessment"):
            factors["prerequisite"] = foundation
            if kind == "practice":
                kind = "foundational"
        if kind not in ("initial_assessment", "reassessment"):
            last = practice.get(track.pk)
            if not last or last < now - timedelta(days=14):
                factors["practice"] = (
                    0.5 if not last else 1,
                    "No practice was logged recently for this skill.",
                )
            if risks.get(track.pk) in ("moderate", "high", "critical"):
                factors["retention"] = (
                    0.5 if risks[track.pk] == "moderate" else 1,
                    f"The experimental retention band is {risks[track.pk]}.",
                )
        if fmt in preference.formats:
            factors["format"] = (1, "This uses one of your preferred formats.")
        if preference.difficulty and difficulty == preference.difficulty:
            factors["difficulty"] = (1, "This matches your preferred difficulty.")
        if minutes <= preference.daily_minutes:
            close = abs(minutes - preference.practice_minutes) <= 5
            factors["duration"] = (
                1 if close else 0.5,
                f"This fits your {preference.daily_minutes}-minute budget.",
            )
        choice = signals.get(key, ("", ""))[0]
        adjustment = {
            "helpful": 6,
            "not_helpful": -12,
            "too_easy": -12,
            "too_difficult": -12,
            "already_familiar": -20,
            "not_relevant": -20,
            "another_format": -8,
        }.get(choice, 0) - (4 if fmt in format_dislikes else 0)
        reasons = [reason for _, reason in factors.values()]
        if adjustment:
            reasons.append("Your saved feedback adjusts the priority.")
        if kind == "initial_assessment":
            reasons.insert(0, "A published assessment can give you a first measured baseline.")
        output.append(
            {
                "key": key,
                "user_skill": track.pk,
                "skill": track.skill.name,
                "topic": topic,
                "title": title,
                "type": kind,
                "format": fmt,
                "difficulty": difficulty,
                "minutes": minutes,
                "objective": objective,
                "priority": rank(factors, adjustment),
                "policy": POLICY,
                "method": "deterministic",
                "reasons": reasons or ["This activity matches a skill you track."],
                "factors": {
                    name: {"contribution": round(WEIGHTS[name] * value, 2), "reason": reason}
                    for name, (value, reason) in factors.items()
                },
                "feedback_adjustment": adjustment,
                "evidence": observed if "assessment" in factors else None,
                **({"adaptive_observation": adaptive} if adaptive else {}),
                "source": "server_graded_assessment"
                if observed and "assessment" in factors
                else "server_graded_adaptive_assessment"
                if adaptive
                else "learning_planning",
                "limitations": observed["limitations"]
                if observed and "assessment" in factors
                else "Based on the assigned questions in one adaptive attempt. Review is a suggestion."
                if adaptive
                else "Learning recommendations and recorded practice do not verify competency.",
                **details,
            }
        )

    activities = list(
        ActivityTemplate.objects.filter(active=True, topic__skill_id__in=catalogue)
        .select_related("topic")
        .order_by("pk")[:750]
    )
    covered = {item.topic.skill_id for item in activities}
    for track in tracks:
        rows = available.get(track.skill_id, [])
        if rows:
            best = min(
                rows,
                key=lambda row: (
                    row["duration_minutes"] > preference.daily_minutes,
                    row["difficulty"] != (preference.difficulty or "beginner"),
                    row["duration_minutes"],
                    row["assessment_id"],
                ),
            )
            due = schedules.get(track.pk)
            if track.pk not in assessed or due and due <= today + timedelta(days=7):
                kind = "reassessment" if due and track.pk in assessed else "initial_assessment"
                candidate(
                    track,
                    f"assessment-{best['assessment_id']}",
                    best["title"],
                    kind,
                    Format.ASSESSMENT,
                    "",
                    best["difficulty"],
                    best["duration_minutes"],
                    "Measure performance on this assessment form.",
                    assessment=best["assessment_id"],
                    due=due.isoformat() if due else None,
                )
        fixed = evidence.get(track.pk, {})
        topics = {
            **fixed,
            **{
                key: topic
                for key, topic in adaptive_topics.get(track.pk, {}).items()
                if key not in fixed
            },
        }
        for topic in list(topics.values())[:8]:
            if topic.get("review_suggested") or topic.get("status") in (
                "review_suggested",
                "partial",
                "stale",
            ):
                candidate(
                    track,
                    f"review-{topic['topic_id'][:90]}",
                    f"Review {topic['topic']}",
                    "review",
                    Format.REVISION,
                    topic["topic"],
                    topic["difficulty"],
                    min(preference.practice_minutes, 15),
                    "Review the underlying concept using your own example.",
                    instructions="Explain the concept in your own words and work through one example you create.",
                    completion="Record your example and one question you want to practise next.",
                )
        if track.skill_id not in covered:
            candidate(
                track,
                "practice-refresh",
                f"Practise {track.skill.name}",
                "practice",
                Format.PRACTICE,
                "",
                "",
                preference.practice_minutes,
                track.objective or "Repeat one task on this skill.",
                instructions="Choose one repeatable task. Work independently and note one point to revisit.",
                completion="Record the task and one observation about your practice.",
            )
    for item in activities:
        candidate(
            catalogue[item.topic.skill_id],
            f"activity-{item.slug}",
            item.title,
            "practice",
            Format.PRACTICE,
            item.topic.name,
            item.difficulty,
            item.minutes,
            item.objective,
            instructions=item.instructions,
            completion=item.completion,
        )
    for item in (
        Resource.objects.filter(
            active=True,
            topic__skill_id__in=catalogue,
            verification=Resource.Verification.VERIFIED,
        )
        .select_related("topic")
        .order_by("pk")[:750]
    ):
        candidate(
            catalogue[item.topic.skill_id],
            f"resource-{item.slug}",
            item.title,
            "resource",
            item.format,
            item.topic.name,
            item.difficulty,
            item.minutes,
            item.objective,
            resource=item.pk,
            provider=item.provider,
            url=item.url,
            description=item.description,
        )
    return sorted(output, key=lambda row: (-row["priority"], row["minutes"], row["key"]))
