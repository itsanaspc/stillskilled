from collections import Counter, defaultdict
from datetime import timedelta

from django.db import transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from core.records import lock_account
from skills.selectors import owned_skills

from .adaptive_models import AdaptiveAssignment, AdaptiveAttempt, AdaptiveBankItem, AdaptiveStart
from .adaptive_policy import LIMITATIONS, SELECTORS, grade, policy_for, sufficient, target_level
from .grading import compile_question, normalize_text, percentage, public_question, validate_answer
from .models import AssessmentResult, Difficulty

Status = AdaptiveAttempt.Status


def published_pools(skill_ids):
    entries = (
        AdaptiveBankItem.objects.filter(
            skill_id__in=skill_ids,
            published=True,
            review_status__in=(
                AdaptiveBankItem.Review.AUTHOR_CHECKED,
                AdaptiveBankItem.Review.INDEPENDENTLY_REVIEWED,
            ),
            question_version__is_locked=True,
            skill__is_active=True,
            skill__category__is_active=True,
            skill__source="system",
        )
        .select_related("question_version__question")
        .prefetch_related("question_version__options")
        .order_by("question_version__question__slug", "-question_version__version")
    )
    pools = defaultdict(dict)
    for entry in entries:
        version = entry.question_version
        identity = version.question.slug
        pool = pools[entry.skill_id]
        if identity not in pool:
            pool[identity] = {
                **compile_question(version),
                "identity": identity,
                "version": version.version,
                "skill_id": entry.skill_id,
                "subject": entry.subject,
                "review_status": entry.review_status,
            }
    return {skill_id: list(pool.values()) for skill_id, pool in pools.items()}


def published_pool(skill_id):
    return published_pools([skill_id]).get(skill_id, [])


def availability(user):
    tracks = (
        owned_skills(user).filter(is_archived=False, skill__is_active=True).select_related("skill")
    )
    now = timezone.now()
    open_attempts = dict(
        AdaptiveAttempt.objects.filter(
            user_skill__in=tracks,
            status=Status.ACTIVE,
            expires_at__gt=now,
        ).values_list("user_skill_id", "pk")
    )
    pools = published_pools([track.skill_id for track in tracks])
    for track in tracks:
        pool = pools.get(track.skill_id, [])
        policy = policy_for(pool)
        yield {
            "user_skill": track.pk,
            "skill_id": track.skill_id,
            "skill_name": track.skill.name,
            "available": sufficient(pool, policy),
            "duration_minutes": policy["duration_minutes"],
            "minimum": policy["minimum"],
            "maximum": policy["maximum"],
            "resume_attempt": open_attempts.get(track.pk),
        }


def starting_context(track, requested, now):
    if requested:
        return {"starting_difficulty": requested, "source": "requested"}
    prior = (
        AssessmentResult.objects.filter(
            attempt__user_skill=track,
            attempt__user_id=track.user_id,
            attempt__assessment_version__assessment__skill_id=track.skill_id,
            attempt__status="completed",
            completed_at__gte=now - timedelta(days=180),
            completed_at__lte=now,
        )
        .select_related("attempt__assessment_version")
        .first()
    )
    if prior:
        difficulty = (
            Difficulty.BEGINNER
            if prior.percentage < 50
            else prior.attempt.assessment_version.difficulty
        )
        return {
            "starting_difficulty": difficulty,
            "source": "standard_assessment",
            "result_id": prior.pk,
        }
    return {"starting_difficulty": Difficulty.INTERMEDIATE, "source": "default"}


def history_for(user):
    return AdaptiveAttempt.objects.filter(user_skill__in=owned_skills(user))


def summarize(attempt, rows, questions, reason):
    topics = {
        name: {"topic": name, "assigned": 0, "answered": 0, "review_suggested": False}
        for name in attempt.policy["required_topics"]
    }
    difficulty = dict.fromkeys(Difficulty.values, 0)
    outcomes = dict.fromkeys(("correct", "incorrect", "partial"), 0)
    earned = available = 0
    for row in rows:
        question = questions[row.identity]
        entry = topics.setdefault(
            question["topic"],
            {
                "topic": question["topic"],
                "assigned": 0,
                "answered": 0,
                "review_suggested": False,
            },
        )
        entry["assigned"] += 1
        difficulty[question["difficulty"]] += 1
        available += question["marks"]
        if row.answered_at is None:
            continue
        entry["answered"] += 1
        earned += row.awarded_marks
        if row.awarded_marks == question["marks"]:
            outcomes["correct"] += 1
        else:
            entry["review_suggested"] = True
            entry["difficulty"] = question["difficulty"]
            outcomes["partial" if row.awarded_marks else "incorrect"] += 1
    return {
        "type": "adaptive",
        "provenance": "server_graded_adaptive_assessment",
        "policy": attempt.policy["version"],
        "status": attempt.status,
        "stop_reason": reason,
        "assigned": len(rows),
        "answered": sum(outcomes.values()),
        "marks_awarded": earned,
        "marks_available": available,
        "observed_percentage": str(percentage(earned, available)) if available else None,
        "difficulty_distribution": difficulty,
        "topic_coverage": list(topics.values()),
        "missing_required_topics": [
            name for name in attempt.policy["required_topics"] if not topics[name]["answered"]
        ],
        "outcomes": outcomes,
        "duration_seconds": int((attempt.finished_at - attempt.started_at).total_seconds()),
        "limitations": LIMITATIONS,
    }


def finish(attempt, rows, questions, status, reason, now):
    attempt.status = status
    attempt.finished_at = min(now, attempt.expires_at)
    attempt.result = summarize(attempt, rows, questions, reason)
    attempt.save(update_fields=("status", "finished_at", "result"))


def expire(attempt, rows, questions, now):
    if attempt.status == Status.ACTIVE and now >= attempt.expires_at:
        finish(attempt, rows, questions, Status.EXPIRED, "deadline", now)


def assign_next(attempt, rows, questions, now):
    answered = [row for row in rows if row.answered_at is not None]
    covered = Counter(questions[row.identity]["topic"] for row in answered)
    required = attempt.policy["required_topics"]
    missing = set(required) - covered.keys()
    if len(answered) >= attempt.policy["maximum"]:
        status = Status.INSUFFICIENT if missing else Status.COMPLETED
        finish(attempt, rows, questions, status, "question_limit", now)
        return
    if len(answered) >= attempt.policy["minimum"] and not missing:
        finish(attempt, rows, questions, Status.COMPLETED, "target_met", now)
        return
    target = target_level(
        attempt.context["starting_difficulty"],
        [(row.awarded_marks, questions[row.identity]["marks"]) for row in answered],
    )
    selection = SELECTORS[attempt.policy["version"]](
        attempt.pool,
        required,
        {row.identity for row in rows},
        covered,
        attempt.context["prior_assignments"],
        target,
    )
    if selection is None:
        status = Status.INSUFFICIENT if missing else Status.INCOMPLETE
        finish(attempt, rows, questions, status, "pool_exhausted", now)
        return
    question, audit = selection
    rows.append(
        AdaptiveAssignment.objects.create(
            attempt=attempt,
            identity=question["identity"],
            position=len(rows) + 1,
            audit=audit,
        )
    )


def history_row(attempt, now):
    status = attempt.status
    if status == Status.ACTIVE and now >= attempt.expires_at:
        status = Status.EXPIRED
    return {
        "id": attempt.pk,
        "type": "adaptive",
        "status": status,
        "user_skill": attempt.user_skill_id,
        "skill_name": attempt.skill_name,
        "started_at": attempt.started_at,
        "expires_at": attempt.expires_at,
        "finished_at": attempt.finished_at,
    }


def session_data(attempt, rows, questions, now):
    data = {
        **history_row(attempt, now),
        "server_time": now,
        "minimum": attempt.policy["minimum"],
        "maximum": attempt.policy["maximum"],
        "question": None,
        "answered": sum(row.answered_at is not None for row in rows),
        "result": attempt.result,
    }
    if attempt.status == Status.ACTIVE:
        row = rows[-1]
        question = public_question(questions[row.identity])
        del question["id"]
        data["question"] = {**question, "assignment": str(row.token), "number": row.position}
    return data


@transaction.atomic
def start(user, track_id, key, requested=None):
    lock_account(user)
    # Lock only the membership row. Every start for that membership serializes here.
    track = get_object_or_404(
        owned_skills(user).select_for_update(of=("self",)).filter(pk=track_id)
    )
    now = timezone.now()
    previous = AdaptiveStart.objects.filter(user_skill=track, key=key).first()
    attempt_id = previous.attempt_id if previous else None
    active = AdaptiveAttempt.objects.select_for_update().filter(user_skill=track)
    attempt = (
        active.filter(pk=attempt_id).first()
        if previous
        else active.filter(status=Status.ACTIVE).first()
    )
    if attempt:
        now = timezone.now()
        rows = list(attempt.items.all())
        questions = {q["identity"]: q for q in attempt.pool}
        expire(attempt, rows, questions, now)
        if previous or attempt.status == Status.ACTIVE:
            if not previous:
                AdaptiveStart.objects.create(user_skill=track, key=key, attempt=attempt)
            return session_data(attempt, rows, questions, now), False
        # Persist expiry even if the catalogue below is now unavailable.
    if track.is_archived:
        return None, False
    pool = published_pool(track.skill_id)
    policy = policy_for(pool)
    if not sufficient(pool, policy):
        return None, False
    context = starting_context(track, requested, now)
    exposure = (
        AdaptiveAssignment.objects.filter(attempt__user_skill=track)
        .order_by()
        .values("identity")
        .annotate(total=Count("pk"))
    )
    context["prior_assignments"] = {entry["identity"]: entry["total"] for entry in exposure}
    attempt = AdaptiveAttempt.objects.create(
        user_skill=track,
        skill_name=track.skill.name,
        started_at=now,
        expires_at=now + timedelta(minutes=policy["duration_minutes"]),
        pool=pool,
        policy=policy,
        context=context,
    )
    AdaptiveStart.objects.create(user_skill=track, key=key, attempt=attempt)
    rows = []
    questions = {q["identity"]: q for q in pool}
    assign_next(attempt, rows, questions, now)
    return session_data(attempt, rows, questions, now), True


@transaction.atomic
def session(user, attempt_id, *, assignment=None, answer=None, end=False):
    attempt = get_object_or_404(
        history_for(user).select_for_update(of=("self",)),
        pk=attempt_id,
    )
    now = timezone.now()
    rows = list(attempt.items.all())
    questions = {q["identity"]: q for q in attempt.pool}
    expire(attempt, rows, questions, now)
    if attempt.status == Status.ACTIVE and end:
        finish(attempt, rows, questions, Status.INCOMPLETE, "ended_by_user", now)
    elif attempt.status == Status.ACTIVE and assignment is not None:
        current = rows[-1]
        if current.token != assignment:
            if not any(row.token == assignment and row.answered_at for row in rows):
                raise ValidationError({"assignment": "This is not the current assignment."})
        else:
            question = questions[current.identity]
            validate_answer(question, answer)
            if answer is None or (isinstance(answer, str) and not normalize_text(answer, False)):
                raise ValidationError({"answer": "Enter an answer before continuing."})
            current.answer = answer
            current.awarded_marks = grade(attempt.policy, question, answer)
            current.answered_at = now
            current.save(update_fields=("answer", "awarded_marks", "answered_at"))
            assign_next(attempt, rows, questions, now)
    return session_data(attempt, rows, questions, now)
