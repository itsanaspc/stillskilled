from django.utils import timezone
from rest_framework import serializers

from core.records import StrictFieldsMixin

from .models import INTERVALS, AssessmentAttempt, Difficulty
from .workflows import expired


class StartInput(StrictFieldsMixin, serializers.Serializer):
    user_skill = serializers.IntegerField(min_value=1)


class AnswerInput(StrictFieldsMixin, serializers.Serializer):
    question_id = serializers.IntegerField(min_value=1)
    answer = serializers.JSONField(allow_null=True)


class ResponsesInput(StrictFieldsMixin, serializers.Serializer):
    responses = AnswerInput(many=True, max_length=40, required=False, default=list)


class ScheduleInput(StrictFieldsMixin, serializers.Serializer):
    interval_days = serializers.ChoiceField(choices=INTERVALS)
    enabled = serializers.BooleanField()


class CatalogueFilter(serializers.Serializer):
    skill = serializers.IntegerField(min_value=1, required=False)
    difficulty = serializers.ChoiceField(choices=Difficulty.values, required=False)
    subject = serializers.CharField(max_length=80, required=False)
    topic = serializers.CharField(max_length=80, required=False)


class AttemptFilter(serializers.Serializer):
    user_skill = serializers.IntegerField(min_value=1, required=False)
    status = serializers.ChoiceField(choices=AssessmentAttempt.Status.values, required=False)


def assessment_data(version):
    questions = version.snapshot["questions"]
    return {
        "id": version.assessment_id,
        "slug": version.assessment.slug,
        "version": version.version,
        "skill_id": version.assessment.skill_id,
        "scope": version.snapshot["scope"],
        "title": version.title,
        "description": version.description,
        "difficulty": version.difficulty,
        "duration_minutes": version.duration_minutes,
        "passing_percentage": version.passing_percentage,
        "question_count": len(questions),
        "subject": version.subject,
        "form_group": version.form_group,
        "topics": sorted({row["topic"] for row in questions if row.get("topic")}),
        "learning_objectives": list(
            dict.fromkeys(
                row["learning_objective"] for row in questions if row.get("learning_objective")
            )
        ),
    }


def attempt_data(attempt, *, now=None):
    now = now or timezone.now()
    return {
        "id": attempt.pk,
        "user_skill": attempt.user_skill_id,
        "assessment": assessment_data(attempt.assessment_version),
        "status": AssessmentAttempt.Status.EXPIRED if expired(attempt, now) else attempt.status,
        "started_at": attempt.started_at,
        "expires_at": attempt.expires_at,
        "submitted_at": attempt.submitted_at,
        "completed_at": attempt.completed_at,
        "server_time": now,
    }


def result_summary(result):
    return {
        "id": result.pk,
        "attempt_id": result.attempt_id,
        "user_skill": result.attempt.user_skill_id,
        "assessment": assessment_data(result.attempt.assessment_version),
        "total_marks": result.total_marks,
        "maximum_marks": result.maximum_marks,
        "percentage": float(result.percentage),
        "passed": result.passed,
        "grading_method": result.grading_method,
        "grading_version": result.grading_version,
        "completed_at": result.completed_at,
    }


def schedule_data(entry):
    return {
        "user_skill": entry.user_skill_id,
        "skill_name": entry.user_skill.skill.name,
        "skill_id": entry.user_skill.skill_id,
        "interval_days": entry.interval_days,
        "status": entry.status,
        "reason": entry.reason,
        "recommended_for": entry.recommended_for,
    }
