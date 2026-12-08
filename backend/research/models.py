import uuid

from django.conf import settings
from django.db import models


class ResearchConsentEvent(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    participating = models.BooleanField()
    policy_version = models.CharField(max_length=32)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-recorded_at", "-pk")
        indexes = [
            models.Index(fields=("user", "-recorded_at", "-id"), name="research_consent_latest_idx")
        ]

    def __str__(self):
        return f"Research consent event {self.pk}"


class ResearchPrivacyMarker(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    invalidated_at = models.DateTimeField(null=True, editable=False)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(id=1), name="research_one_privacy_marker")
        ]

    def __str__(self):
        return "Research export invalidation marker"


class ModelExperiment(models.Model):
    class Status(models.TextChoices):
        EVALUATED = "evaluated", "Evaluated"
        REJECTED = "rejected", "Rejected"
        APPROVED = "approved", "Approved for experimental use"
        RETIRED = "retired", "Retired"
        INVALIDATED = "invalidated", "Invalidated"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    directory = models.CharField(max_length=80, unique=True)
    manifest_sha256 = models.CharField(max_length=64)
    prepared_dataset_id = models.CharField(max_length=64)
    source_exported_at = models.DateTimeField(db_index=True)
    protocol = models.CharField(max_length=24)
    algorithm = models.CharField(max_length=24, blank=True)
    model_version = models.CharField(max_length=64, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices)
    operator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name="research_experiments",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="research_model_approvals",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    review_note = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ("-created_at",)
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    status__in=("evaluated", "rejected", "approved", "retired", "invalidated")
                ),
                name="research_model_status_valid",
            ),
            models.UniqueConstraint(
                fields=("status",),
                condition=models.Q(status="approved"),
                name="research_single_approved_model",
            ),
            models.CheckConstraint(
                condition=~models.Q(status="approved")
                | (
                    models.Q(approved_at__isnull=False)
                    & ~models.Q(review_note="")
                    & ~models.Q(model_version="")
                ),
                name="research_model_approval_metadata",
            ),
        ]

    def __str__(self):
        return f"Experiment {self.pk}"


class ModelHoldoutUse(models.Model):
    experiment = models.ForeignKey(ModelExperiment, on_delete=models.PROTECT)
    protocol = models.CharField(max_length=24)
    observation_digest = models.CharField(max_length=64)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("protocol", "observation_digest"),
                name="research_holdout_single_confirmation",
            ),
        ]

    def __str__(self):
        return f"Holdout reservation for {self.experiment_id}"
