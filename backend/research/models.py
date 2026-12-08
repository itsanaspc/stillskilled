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
