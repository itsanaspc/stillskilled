from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models import F, Q

from skills.models import Skill, Timestamps, UserSkill

from .adaptive_models import AdaptiveAssignment, AdaptiveAttempt, AdaptiveBankItem, AdaptiveStart  # noqa: F401


class Difficulty(models.TextChoices):
    BEGINNER = "beginner", "Beginner"
    INTERMEDIATE = "intermediate", "Intermediate"
    ADVANCED = "advanced", "Advanced"


class Assessment(Timestamps):
    slug = models.SlugField(unique=True)
    skill = models.ForeignKey(Skill, on_delete=models.PROTECT, related_name="assessments")

    def __str__(self):
        return self.slug


class AssessmentVersion(Timestamps):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        RETIRED = "retired", "Retired"

    assessment = models.ForeignKey(Assessment, on_delete=models.PROTECT, related_name="versions")
    version = models.PositiveSmallIntegerField()
    title = models.CharField(max_length=140)
    description = models.TextField()
    difficulty = models.CharField(max_length=16, choices=Difficulty.choices)
    duration_minutes = models.PositiveSmallIntegerField()
    passing_percentage = models.PositiveSmallIntegerField(default=70)
    subject = models.CharField(max_length=80, blank=True)
    form_group = models.SlugField(max_length=80, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    snapshot = models.JSONField(default=dict, editable=False)
    published_at = models.DateTimeField(null=True, editable=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("assessment", "version"), name="assessment_version_unique"
            ),
            models.UniqueConstraint(
                fields=("assessment",),
                condition=Q(status="published"),
                name="assessment_one_published",
            ),
            models.CheckConstraint(
                condition=Q(
                    version__gte=1,
                    duration_minutes__range=(1, 120),
                    passing_percentage__range=(1, 100),
                ),
                name="assessment_version_bounds",
            ),
            models.CheckConstraint(
                condition=Q(status="draft", published_at__isnull=True)
                | Q(status__in=("published", "retired"), published_at__isnull=False),
                name="assessment_publication_state",
            ),
            models.CheckConstraint(
                condition=Q(difficulty__in=Difficulty.values),
                name="assessment_difficulty_valid",
            ),
        ]

    def __str__(self):
        return f"{self.title} (v{self.version})"

    def save(self, *args, **kwargs):
        previous = type(self).objects.filter(pk=self.pk).first()
        if previous and previous.status != self.Status.DRAFT:
            fixed = (
                "assessment_id",
                "version",
                "title",
                "description",
                "difficulty",
                "duration_minutes",
                "passing_percentage",
                "subject",
                "form_group",
                "snapshot",
                "published_at",
            )
            if any(getattr(previous, name) != getattr(self, name) for name in fixed) or (
                self.status != previous.status
                and not (
                    previous.status == self.Status.PUBLISHED and self.status == self.Status.RETIRED
                )
            ):
                raise ValidationError("Published content is immutable. Create a new draft version.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        if self.status != self.Status.DRAFT:
            raise ValidationError("Retire published versions to preserve their history.")
        return super().delete(*args, **kwargs)


class Question(models.Model):
    slug = models.SlugField(unique=True, max_length=100)

    def __str__(self):
        return self.slug


class QuestionVersion(Timestamps):
    class Kind(models.TextChoices):
        SINGLE = "single", "Single choice"
        MULTIPLE = "multiple", "Multiple choice"
        BOOLEAN = "boolean", "True or false"
        SHORT = "short", "Short answer"
        CODE = "code_reading", "Code reading"
        DEBUG = "debugging", "Debugging"
        TROUBLESHOOT = "troubleshooting", "Troubleshooting"
        COMMAND = "command", "Command interpretation"
        SCENARIO = "scenario", "Practical scenario"

    question = models.ForeignKey(Question, on_delete=models.PROTECT, related_name="versions")
    version = models.PositiveSmallIntegerField()
    kind = models.CharField(max_length=18, choices=Kind.choices)
    content = models.TextField()
    difficulty = models.CharField(max_length=16, choices=Difficulty.choices)
    marks = models.PositiveSmallIntegerField(default=1)
    explanation = models.TextField()
    practice_topic = models.CharField(max_length=180)
    topic = models.CharField(max_length=80, blank=True)
    subtopic = models.CharField(max_length=80, blank=True)
    learning_objective = models.CharField(max_length=220, blank=True)
    rubric = models.JSONField(default=dict, blank=True)
    is_locked = models.BooleanField(default=False, editable=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("question", "version"), name="question_version_unique"),
            models.CheckConstraint(
                condition=Q(version__gte=1, marks__range=(1, 100)), name="question_version_bounds"
            ),
        ]

    def __str__(self):
        return f"{self.question} (v{self.version})"

    @transaction.atomic
    def save(self, *args, **kwargs):
        if type(self).objects.select_for_update().filter(pk=self.pk, is_locked=True).exists():
            raise ValidationError("Published question versions cannot be edited.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        if self.is_locked:
            raise ValidationError("Published question versions cannot be deleted.")
        return super().delete(*args, **kwargs)


class QuestionOption(models.Model):
    question_version = models.ForeignKey(
        QuestionVersion, on_delete=models.CASCADE, related_name="options"
    )
    content = models.CharField(max_length=400)
    position = models.PositiveSmallIntegerField()
    is_correct = models.BooleanField(default=False)

    class Meta:
        ordering = ("position",)
        constraints = [
            models.UniqueConstraint(
                fields=("question_version", "position"), name="question_option_order_unique"
            ),
            models.CheckConstraint(
                condition=Q(position__gte=1), name="question_option_order_positive"
            ),
        ]

    def __str__(self):
        return self.content

    @transaction.atomic
    def save(self, *args, **kwargs):
        parent = QuestionVersion.objects.select_for_update().get(pk=self.question_version_id)
        previous = (
            type(self)
            .objects.filter(pk=self.pk)
            .values_list("question_version_id", flat=True)
            .first()
        )
        if parent.is_locked or (previous and previous != parent.pk):
            raise ValidationError("Options belong to one editable question version.")
        return super().save(*args, **kwargs)

    @transaction.atomic
    def delete(self, *args, **kwargs):
        if QuestionVersion.objects.select_for_update().get(pk=self.question_version_id).is_locked:
            raise ValidationError("Published question options cannot be deleted.")
        return super().delete(*args, **kwargs)


class AssessmentItem(models.Model):
    assessment_version = models.ForeignKey(
        AssessmentVersion, on_delete=models.CASCADE, related_name="items"
    )
    question_version = models.ForeignKey(
        QuestionVersion, on_delete=models.PROTECT, related_name="assessment_items"
    )
    position = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ("position",)
        constraints = [
            models.UniqueConstraint(
                fields=("assessment_version", "position"), name="assessment_item_order_unique"
            ),
            models.UniqueConstraint(
                fields=("assessment_version", "question_version"),
                name="assessment_item_question_unique",
            ),
            models.CheckConstraint(
                condition=Q(position__gte=1), name="assessment_item_order_positive"
            ),
        ]

    def __str__(self):
        return str(self.question_version)

    @transaction.atomic
    def save(self, *args, **kwargs):
        parent = AssessmentVersion.objects.select_for_update().get(pk=self.assessment_version_id)
        previous = (
            type(self)
            .objects.filter(pk=self.pk)
            .values_list("assessment_version_id", flat=True)
            .first()
        )
        if parent.status != AssessmentVersion.Status.DRAFT or (previous and previous != parent.pk):
            raise ValidationError("Questions can only be arranged in their draft assessment.")
        return super().save(*args, **kwargs)

    @transaction.atomic
    def delete(self, *args, **kwargs):
        parent = AssessmentVersion.objects.select_for_update().get(pk=self.assessment_version_id)
        if parent.status != AssessmentVersion.Status.DRAFT:
            raise ValidationError("Published assessment questions cannot be removed.")
        return super().delete(*args, **kwargs)


class AssessmentAttempt(models.Model):
    class Status(models.TextChoices):
        IN_PROGRESS = "in_progress", "In progress"
        COMPLETED = "completed", "Completed"
        EXPIRED = "expired", "Expired"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="assessment_attempts"
    )
    user_skill = models.ForeignKey(
        UserSkill, on_delete=models.CASCADE, related_name="assessment_attempts"
    )
    assessment_version = models.ForeignKey(
        AssessmentVersion, on_delete=models.PROTECT, related_name="attempts"
    )
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.IN_PROGRESS)
    started_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    submitted_at = models.DateTimeField(null=True)
    completed_at = models.DateTimeField(null=True)

    class Meta:
        ordering = ("-started_at", "-pk")
        constraints = [
            models.UniqueConstraint(
                fields=("user_skill",),
                condition=Q(status="in_progress"),
                name="attempt_one_open_per_skill",
            ),
            models.CheckConstraint(
                condition=Q(expires_at__gt=F("started_at")), name="attempt_expiry_after_start"
            ),
            models.CheckConstraint(
                condition=Q(
                    status__in=("in_progress", "expired"),
                    submitted_at__isnull=True,
                    completed_at__isnull=True,
                )
                | Q(
                    status="completed",
                    submitted_at__gte=F("started_at"),
                    submitted_at__lt=F("expires_at"),
                    completed_at__gte=F("submitted_at"),
                    submitted_at__isnull=False,
                    completed_at__isnull=False,
                ),
                name="attempt_completion_state",
            ),
        ]
        indexes = [models.Index(fields=("user", "-started_at"), name="attempt_user_started_idx")]

    def __str__(self):
        return f"Attempt {self.pk} · {self.assessment_version}"


class AssessmentResponse(models.Model):
    attempt = models.ForeignKey(
        AssessmentAttempt, on_delete=models.CASCADE, related_name="responses"
    )
    question_version = models.ForeignKey(
        QuestionVersion, on_delete=models.PROTECT, related_name="responses"
    )
    answer = models.JSONField(null=True)
    awarded_marks = models.PositiveSmallIntegerField(null=True)
    feedback = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("attempt", "question_version"), name="attempt_response_unique"
            ),
        ]

    def __str__(self):
        return f"Attempt {self.attempt_id} response {self.question_version_id}"


class AssessmentResult(models.Model):
    attempt = models.OneToOneField(
        AssessmentAttempt, on_delete=models.CASCADE, related_name="result"
    )
    total_marks = models.PositiveIntegerField()
    maximum_marks = models.PositiveIntegerField()
    percentage = models.DecimalField(max_digits=5, decimal_places=2)
    passed = models.BooleanField()
    grading_method = models.CharField(max_length=24)
    grading_version = models.PositiveSmallIntegerField()
    completed_at = models.DateTimeField()

    class Meta:
        ordering = ("-completed_at", "-pk")
        constraints = [
            models.CheckConstraint(
                condition=Q(
                    maximum_marks__gt=0,
                    total_marks__lte=F("maximum_marks"),
                    percentage__range=(0, 100),
                ),
                name="assessment_result_bounds",
            ),
        ]

    def __str__(self):
        return f"Attempt {self.attempt_id}: {self.percentage}%"


INTERVALS = (14, 30, 60, 90)


class AssessmentSchedule(Timestamps):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Scheduled"
        DISABLED = "disabled", "Disabled"

    class Reason(models.TextChoices):
        PREFERENCE = "preference", "User preference"
        COMPLETED = "completed", "Assessment completion"

    user_skill = models.OneToOneField(
        UserSkill, on_delete=models.CASCADE, related_name="assessment_schedule"
    )
    interval_days = models.PositiveSmallIntegerField(default=30)
    recommended_for = models.DateField(null=True)
    reason = models.CharField(max_length=12, choices=Reason.choices)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.SCHEDULED)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(interval_days__in=INTERVALS), name="assessment_interval_valid"
            ),
            models.CheckConstraint(
                condition=Q(status="scheduled", recommended_for__isnull=False)
                | Q(status="disabled", recommended_for__isnull=True),
                name="assessment_schedule_state",
            ),
        ]
        indexes = [
            models.Index(fields=("status", "recommended_for"), name="assessment_schedule_date_idx")
        ]

    def __str__(self):
        return f"Reassessment for {self.user_skill}"
