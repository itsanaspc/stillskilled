import uuid

from django.db import models
from django.db.models import F, Q


class AdaptiveBankItem(models.Model):
    """Publication and subject scope for adaptive-only question versions."""

    class Review(models.TextChoices):
        UNREVIEWED = "unreviewed", "Unreviewed"
        AUTHOR_CHECKED = "author_checked", "Author checked"
        INDEPENDENTLY_REVIEWED = "independent", "Independently reviewed"

    skill = models.ForeignKey("skills.Skill", on_delete=models.PROTECT)
    subject = models.CharField(max_length=80)
    question_version = models.OneToOneField("assessments.QuestionVersion", on_delete=models.PROTECT)
    published = models.BooleanField(default=False)
    review_status = models.CharField(
        max_length=24, choices=Review.choices, default=Review.UNREVIEWED
    )

    def __str__(self):
        return str(self.question_version)


class AdaptiveAttempt(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "in_progress", "In progress"
        COMPLETED = "completed", "Completed"
        EXPIRED = "expired", "Expired"
        INCOMPLETE = "incomplete", "Incomplete"
        INSUFFICIENT = "insufficient_coverage", "Insufficient coverage"

    user_skill = models.ForeignKey("skills.UserSkill", on_delete=models.CASCADE)
    skill_name = models.CharField(max_length=100)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.ACTIVE)
    started_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    finished_at = models.DateTimeField(null=True)
    policy = models.JSONField()
    pool = models.JSONField()
    context = models.JSONField()
    result = models.JSONField(null=True)

    class Meta:
        ordering = ("-started_at", "-pk")
        indexes = [
            models.Index(fields=("user_skill", "-started_at", "-id"), name="adaptive_track_history")
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["user_skill"],
                condition=Q(status="in_progress"),
                name="adaptive_one_open_per_track",
            ),
            models.CheckConstraint(
                condition=Q(expires_at__gt=F("started_at")),
                name="adaptive_deadline_after_start",
            ),
            models.CheckConstraint(
                condition=Q(status="in_progress", finished_at__isnull=True, result__isnull=True)
                | Q(
                    status__in=("completed", "expired", "incomplete", "insufficient_coverage"),
                    finished_at__gte=F("started_at"),
                    finished_at__lte=F("expires_at"),
                    finished_at__isnull=False,
                    result__isnull=False,
                ),
                name="adaptive_terminal_state",
            ),
        ]

    def __str__(self):
        return f"Adaptive attempt {self.pk}"


class AdaptiveStart(models.Model):
    user_skill = models.ForeignKey("skills.UserSkill", on_delete=models.CASCADE)
    key = models.UUIDField()
    attempt = models.ForeignKey(AdaptiveAttempt, on_delete=models.CASCADE)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user_skill", "key"], name="adaptive_start_once"),
        ]

    def __str__(self):
        return f"Start receipt for adaptive attempt {self.attempt_id}"


class AdaptiveAssignment(models.Model):
    attempt = models.ForeignKey(AdaptiveAttempt, on_delete=models.CASCADE, related_name="items")
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    position = models.PositiveSmallIntegerField()
    identity = models.CharField(max_length=100)
    audit = models.JSONField()
    answer = models.JSONField(null=True)
    awarded_marks = models.PositiveSmallIntegerField(null=True)
    answered_at = models.DateTimeField(null=True)

    class Meta:
        ordering = ("position",)
        constraints = [
            models.UniqueConstraint(fields=["attempt", "position"], name="adaptive_position_once"),
            models.UniqueConstraint(fields=["attempt", "identity"], name="adaptive_question_once"),
            models.UniqueConstraint(
                fields=("attempt",),
                condition=Q(answered_at__isnull=True),
                name="adaptive_one_pending_question",
            ),
            models.CheckConstraint(
                condition=Q(position__gte=1),
                name="adaptive_position_positive",
            ),
            models.CheckConstraint(
                condition=Q(
                    answer__isnull=True, awarded_marks__isnull=True, answered_at__isnull=True
                )
                | Q(answer__isnull=False, awarded_marks__isnull=False, answered_at__isnull=False),
                name="adaptive_response_state",
            ),
        ]

    def __str__(self):
        return f"Adaptive attempt {self.attempt_id}, question {self.position}"
