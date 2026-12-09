from datetime import timedelta
from decimal import ROUND_HALF_UP

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import Throttled, ValidationError

from core.rate_limit import consume_attempt
from core.records import Conflict, lock_account
from skills.models import CompetencyEvidence
from skills.selectors import owned_skills

from .grading import GRADERS, GRADING_METHOD, percentage, validate_answer
from .models import (
    AssessmentAttempt,
    AssessmentResponse,
    AssessmentResult,
    AssessmentSchedule,
    AssessmentVersion,
)


def attempts_for(user):
    return AssessmentAttempt.objects.filter(user=user, user_skill__in=owned_skills(user))


def limit(user, scope):
    if delay := consume_attempt(scope, str(user.pk)):
        raise Throttled(wait=delay)


def expired(attempt, now):
    return attempt.status == AssessmentAttempt.Status.EXPIRED or (
        attempt.status == AssessmentAttempt.Status.IN_PROGRESS and now >= attempt.expires_at
    )


def ensure_open(attempt, now):
    if expired(attempt, now):
        raise Conflict({"code": "attempt_expired", "detail": "This attempt has expired."})
    if attempt.status != AssessmentAttempt.Status.IN_PROGRESS:
        raise Conflict("This attempt has already been completed.")


def lock_skill(user, track_id):
    return get_object_or_404(owned_skills(user).select_for_update(of=("self",)), pk=track_id)


@transaction.atomic
def start(user, version, track_id):
    lock_account(user)
    tracked = lock_skill(user, track_id)
    if tracked.is_archived or tracked.skill_id != version.assessment.skill_id:
        raise ValidationError({"user_skill": "Choose an active tracked skill for this assessment."})
    now = timezone.now()
    open_attempts = attempts_for(user).filter(
        user_skill=tracked, status=AssessmentAttempt.Status.IN_PROGRESS
    )
    open_attempts.filter(expires_at__lte=now).update(status=AssessmentAttempt.Status.EXPIRED)
    if existing := open_attempts.select_related("assessment_version").first():
        if existing.assessment_version.assessment_id == version.assessment_id:
            return existing, False
        raise Conflict(
            {
                "code": "attempt_in_progress",
                "detail": "Complete your active attempt for this skill first.",
                "attempt_id": existing.pk,
            }
        )
    version = AssessmentVersion.objects.select_for_update().get(pk=version.pk)
    if version.status != AssessmentVersion.Status.PUBLISHED:
        raise Conflict("The assessment changed. Reload the catalogue before starting.")
    now = timezone.now()
    return AssessmentAttempt.objects.create(
        user=user,
        user_skill=tracked,
        assessment_version=version,
        started_at=now,
        expires_at=now + timedelta(minutes=version.duration_minutes),
    ), True


def checked_responses(attempt, rows):
    questions = {
        question["id"]: question for question in attempt.assessment_version.snapshot["questions"]
    }
    validated = {}
    for row in rows:
        question_id, answer = row["question_id"], row["answer"]
        if question_id not in questions or question_id in validated:
            raise ValidationError(
                {"responses": "Use distinct questions from this assessment version."}
            )
        validate_answer(questions[question_id], answer)
        validated[question_id] = answer
    return validated


def persist_responses(attempt, answers):
    for question_id, answer in answers.items():
        AssessmentResponse.objects.update_or_create(
            attempt=attempt,
            question_version_id=question_id,
            defaults={"answer": answer},
        )


@transaction.atomic
def save_responses(user, attempt_id, rows):
    attempt = get_object_or_404(attempts_for(user).select_for_update(of=("self",)), pk=attempt_id)
    ensure_open(attempt, timezone.now())
    persist_responses(attempt, checked_responses(attempt, rows))
    return attempt


@transaction.atomic
def submit(user, attempt_id, rows):
    existing = get_object_or_404(attempts_for(user), pk=attempt_id)
    tracked = lock_skill(user, existing.user_skill_id)
    attempt = get_object_or_404(attempts_for(user).select_for_update(of=("self",)), pk=attempt_id)
    if attempt.status == AssessmentAttempt.Status.COMPLETED:
        return attempt.result
    submitted = timezone.now()
    ensure_open(attempt, submitted)
    answers = dict(attempt.responses.values_list("question_version_id", "answer"))
    answers.update(checked_responses(attempt, rows))
    snapshot = attempt.assessment_version.snapshot
    version = snapshot["grading_version"]
    grade = GRADERS[version]
    total, maximum = 0, 0
    for question in snapshot["questions"]:
        answer = answers.get(question["id"])
        awarded, feedback = grade(question, answer)
        AssessmentResponse.objects.update_or_create(
            attempt=attempt,
            question_version_id=question["id"],
            defaults={"answer": answer, "awarded_marks": awarded, "feedback": feedback},
        )
        total += awarded
        maximum += question["marks"]

    finished = timezone.now()
    score = percentage(total, maximum)
    result = AssessmentResult.objects.create(
        attempt=attempt,
        total_marks=total,
        maximum_marks=maximum,
        percentage=score,
        passed=total * 100 >= attempt.assessment_version.passing_percentage * maximum,
        grading_method=GRADING_METHOD,
        grading_version=version,
        completed_at=finished,
    )
    CompetencyEvidence.objects.create(
        user_skill=tracked,
        assessment_result=result,
        source=CompetencyEvidence.Source.ASSESSMENT,
        value=int(score.to_integral_value(rounding=ROUND_HALF_UP)),
        measured_at=finished,
    )
    attempt.status = AssessmentAttempt.Status.COMPLETED
    attempt.submitted_at = submitted
    attempt.completed_at = finished
    attempt.save(update_fields=("status", "submitted_at", "completed_at"))
    schedule, _ = AssessmentSchedule.objects.get_or_create(
        user_skill=tracked,
        defaults={
            "reason": AssessmentSchedule.Reason.COMPLETED,
            "recommended_for": timezone.localdate(finished) + timedelta(days=30),
        },
    )
    if schedule.status == AssessmentSchedule.Status.SCHEDULED:
        schedule.recommended_for = timezone.localdate(finished) + timedelta(
            days=schedule.interval_days
        )
        schedule.reason = AssessmentSchedule.Reason.COMPLETED
        schedule.save(update_fields=("recommended_for", "reason", "updated_at"))
    return result


@transaction.atomic
def configure_schedule(user, track_id, interval_days, enabled):
    tracked = lock_skill(user, track_id)
    if tracked.is_archived:
        raise Conflict("Restore this skill before configuring reassessment.")
    if (
        enabled
        and not AssessmentVersion.objects.filter(
            assessment__skill_id=tracked.skill_id,
            status=AssessmentVersion.Status.PUBLISHED,
            assessment__skill__is_active=True,
            assessment__skill__category__is_active=True,
        ).exists()
    ):
        raise ValidationError({"user_skill": "This skill has no published assessment to schedule."})
    previous = AssessmentResult.objects.filter(
        attempt__user_skill=tracked, attempt__user=user
    ).first()
    anchor = timezone.localdate(previous.completed_at) if previous else timezone.localdate()
    schedule, _ = AssessmentSchedule.objects.update_or_create(
        user_skill=tracked,
        defaults={
            "interval_days": interval_days,
            "recommended_for": anchor + timedelta(days=interval_days) if enabled else None,
            "reason": AssessmentSchedule.Reason.PREFERENCE,
            "status": AssessmentSchedule.Status.SCHEDULED
            if enabled
            else AssessmentSchedule.Status.DISABLED,
        },
    )
    return schedule
