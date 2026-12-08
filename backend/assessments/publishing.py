from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from skills.models import Skill

from .grading import GRADING_VERSION, compile_question, public_question
from .models import Assessment, AssessmentVersion, QuestionVersion


def compile_version(version):
    items = list(
        version.items.select_related("question_version").prefetch_related(
            "question_version__options"
        )
    )
    if not 1 <= len(items) <= 40:
        raise ValidationError("A published assessment requires 1–40 questions.")
    if version.subject and any(
        not item.question_version.topic.strip()
        or not item.question_version.learning_objective.strip()
        or item.question_version.difficulty != version.difficulty
        for item in items
    ):
        raise ValidationError(
            "Classified assessments need aligned question difficulty, topics and objectives."
        )
    return {
        "grading_version": GRADING_VERSION,
        "scope": version.assessment.skill.name,
        "questions": [compile_question(item.question_version) for item in items],
    }


def preview_version(version):
    snapshot = (
        compile_version(version)
        if version.status == AssessmentVersion.Status.DRAFT
        else version.snapshot
    )
    return [public_question(question) for question in snapshot["questions"]]


@transaction.atomic
def publish(version_id):
    candidate = AssessmentVersion.objects.get(pk=version_id)
    assessment = (
        Assessment.objects.select_for_update()
        .select_related("skill")
        .get(pk=candidate.assessment_id)
    )
    version = AssessmentVersion.objects.select_for_update().get(pk=version_id)
    if version.status != AssessmentVersion.Status.DRAFT:
        raise ValidationError("Only drafts can be published.")
    if assessment.skill.source != Skill.Source.SYSTEM:
        raise ValidationError("Assessments require a system catalogue skill.")
    if (
        assessment.versions.filter(version__gte=version.version)
        .exclude(status=AssessmentVersion.Status.DRAFT)
        .exists()
    ):
        raise ValidationError("Publish a higher version number than any previous release.")
    version.full_clean()
    question_ids = list(version.items.values_list("question_version_id", flat=True))
    list(QuestionVersion.objects.select_for_update().filter(pk__in=question_ids).order_by("pk"))
    version.snapshot = compile_version(version)
    QuestionVersion.objects.filter(pk__in=question_ids).update(is_locked=True)
    assessment.versions.filter(status=AssessmentVersion.Status.PUBLISHED).update(
        status=AssessmentVersion.Status.RETIRED
    )
    version.status = AssessmentVersion.Status.PUBLISHED
    version.published_at = timezone.now()
    version.save(update_fields=("status", "snapshot", "published_at", "updated_at"))
    return version


@transaction.atomic
def retire(version_id):
    candidate = AssessmentVersion.objects.get(pk=version_id)
    Assessment.objects.select_for_update().get(pk=candidate.assessment_id)
    version = AssessmentVersion.objects.select_for_update().get(pk=version_id)
    if version.status != AssessmentVersion.Status.PUBLISHED:
        raise ValidationError("Only a published version can be retired.")
    version.status = AssessmentVersion.Status.RETIRED
    version.save(update_fields=("status", "updated_at"))
