import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class Preference(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="recalla_preference",
    )
    cloud_providers = models.JSONField(default=list, blank=True)
    disclosure_version = models.PositiveSmallIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Recalla preferences {self.pk}"


class Conversation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=80, default="New conversation")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-updated_at", "-pk")
        indexes = [models.Index(fields=("user", "-updated_at"), name="recalla_history_idx")]

    def __str__(self):
        return f"Recalla conversation {self.pk}"


class Turn(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        READY = "ready", "Ready"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="turns")
    request_id = models.UUIDField()
    request = models.JSONField()
    reply = models.JSONField(null=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    claim = models.UUIDField(null=True, editable=False)
    claimed_until = models.DateTimeField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    answered_at = models.DateTimeField(null=True)
    revealed_at = models.DateTimeField(null=True)

    class Meta:
        ordering = ("-created_at", "-pk")
        constraints = [
            models.UniqueConstraint(
                fields=("conversation", "request_id"), name="recalla_once_per_key"
            ),
            models.UniqueConstraint(
                fields=("conversation",),
                condition=Q(status="pending"),
                name="recalla_pending_per_chat",
            ),
            models.CheckConstraint(
                condition=Q(
                    status="pending",
                    reply__isnull=True,
                    claim__isnull=False,
                    claimed_until__isnull=False,
                    answered_at__isnull=True,
                )
                | Q(
                    status="ready",
                    reply__isnull=False,
                    claim__isnull=True,
                    claimed_until__isnull=True,
                    answered_at__isnull=False,
                )
                | Q(
                    status="failed",
                    reply__isnull=True,
                    claim__isnull=True,
                    claimed_until__isnull=True,
                    answered_at__isnull=True,
                ),
                name="recalla_turn_state",
            ),
        ]

    def __str__(self):
        return f"Recalla turn {self.pk}"


class Counter(models.Model):
    key = models.CharField(primary_key=True, max_length=90)
    count = models.PositiveIntegerField(default=0)
    blocked_until = models.DateTimeField(null=True)

    def __str__(self):
        return self.key


class ProviderLease(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    expires_at = models.DateTimeField(db_index=True)

    def __str__(self):
        return f"Recalla provider lease {self.pk}"
