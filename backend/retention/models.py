from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q

from .calculation import ALGORITHM, QUALITY, RISKS, validate_thresholds

PARAMETERS = (
    "half_life_days",
    "low_threshold",
    "moderate_threshold",
    "high_threshold",
    "min_coverage",
    "quality_recency_days",
    "quality_min_attempts",
    "quality_min_span_days",
    "practice_gap_days",
)


class RetentionConfiguration(models.Model):
    version = models.AutoField(primary_key=True)
    algorithm = models.CharField(max_length=32, default=ALGORITHM, editable=False)
    half_life_days = models.PositiveSmallIntegerField(
        default=60, validators=[MinValueValidator(1), MaxValueValidator(3650)]
    )
    low_threshold = models.PositiveSmallIntegerField(default=80)
    moderate_threshold = models.PositiveSmallIntegerField(default=60)
    high_threshold = models.PositiveSmallIntegerField(default=40)
    min_coverage = models.PositiveSmallIntegerField(
        default=50, validators=[MinValueValidator(1), MaxValueValidator(100)]
    )
    quality_recency_days = models.PositiveSmallIntegerField(
        default=90, validators=[MinValueValidator(1), MaxValueValidator(365)]
    )
    quality_min_attempts = models.PositiveSmallIntegerField(
        default=2, validators=[MinValueValidator(2), MaxValueValidator(20)]
    )
    quality_min_span_days = models.PositiveSmallIntegerField(
        default=7, validators=[MinValueValidator(1), MaxValueValidator(365)]
    )
    practice_gap_days = models.PositiveSmallIntegerField(
        default=14, validators=[MinValueValidator(1), MaxValueValidator(365)]
    )
    change_reason = models.CharField(max_length=240)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-version",)
        constraints = [
            models.CheckConstraint(
                condition=Q(
                    algorithm=ALGORITHM,
                    half_life_days__range=(1, 3650),
                    min_coverage__range=(1, 100),
                    quality_recency_days__range=(1, 365),
                    quality_min_attempts__range=(2, 20),
                    quality_min_span_days__range=(1, 365),
                    practice_gap_days__range=(1, 365),
                ),
                name="retention_config_bounds",
            ),
            models.CheckConstraint(
                condition=Q(
                    high_threshold__gt=0,
                    moderate_threshold__gt=F("high_threshold"),
                    low_threshold__gt=F("moderate_threshold"),
                    low_threshold__lt=100,
                ),
                name="retention_thresholds_order",
            ),
        ]

    def __str__(self):
        return f"{self.algorithm} configuration {self.version}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Publish a new retention configuration to change assumptions.")
        self.full_clean()
        return super().save(*args, **kwargs)

    def clean(self):
        try:
            validate_thresholds(self.low_threshold, self.moderate_threshold, self.high_threshold)
        except ValueError as error:
            raise ValidationError(str(error)) from error

    def parameters(self):
        return {field: getattr(self, field) for field in PARAMETERS}


class SkillRetentionSnapshot(models.Model):
    user_skill = models.ForeignKey(
        "skills.UserSkill", on_delete=models.CASCADE, related_name="retention_snapshots"
    )
    baseline_evidence = models.ForeignKey(
        "skills.CompetencyEvidence", null=True, blank=True, on_delete=models.SET_NULL
    )
    configuration = models.ForeignKey(RetentionConfiguration, on_delete=models.PROTECT)
    calculation_day = models.DateField()
    calculated_at = models.DateTimeField()
    index = models.DecimalField(max_digits=5, decimal_places=2, null=True)
    risk = models.CharField(max_length=10, choices=[(key, key.title()) for key in RISKS])
    quality = models.CharField(max_length=12, choices=[(key, key.title()) for key in QUALITY])
    parameters = models.JSONField()
    inputs = models.JSONField()

    class Meta:
        ordering = ("-calculation_day",)
        constraints = [
            models.UniqueConstraint(
                fields=("user_skill", "calculation_day"), name="retention_daily_track_uniq"
            ),
            models.CheckConstraint(
                condition=Q(
                    index__isnull=True,
                    baseline_evidence__isnull=True,
                    risk="unknown",
                    quality="insufficient",
                )
                | Q(
                    index__isnull=False,
                    index__range=(0, 100),
                    risk__in=RISKS[:-1],
                    quality__in=QUALITY[1:],
                ),
                name="retention_snapshot_state",
            ),
        ]

    def __str__(self):
        return f"Track {self.user_skill_id} on {self.calculation_day}"
