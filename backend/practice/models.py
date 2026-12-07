from django.db import models
from django.db.models import Q

from skills.models import Timestamps, UserSkill


class PracticeLog(Timestamps):
    class Activity(models.TextChoices):
        EXERCISE = "exercise", "Exercise"
        PROJECT = "project", "Project work"
        REVIEW = "review", "Review"
        COURSE = "course", "Course or workshop"
        OTHER = "other", "Other"

    user_skill = models.ForeignKey(
        UserSkill, on_delete=models.CASCADE, related_name="practice_logs"
    )
    practised_at = models.DateTimeField()
    duration_minutes = models.PositiveSmallIntegerField()
    activity_type = models.CharField(max_length=12, choices=Activity.choices)
    notes = models.TextField(blank=True)
    difficulty = models.PositiveSmallIntegerField(null=True, blank=True)
    confidence = models.PositiveSmallIntegerField(null=True, blank=True)

    class Meta:
        ordering = ("-practised_at", "-pk")
        indexes = [
            models.Index(fields=("user_skill", "-practised_at"), name="practice_skill_date_idx")
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(duration_minutes__range=(1, 480)), name="practice_duration_range"
            ),
            models.CheckConstraint(
                condition=Q(difficulty__isnull=True) | Q(difficulty__range=(1, 5)),
                name="practice_difficulty_range",
            ),
            models.CheckConstraint(
                condition=Q(confidence__isnull=True) | Q(confidence__range=(1, 5)),
                name="practice_confidence_range",
            ),
            models.CheckConstraint(
                condition=Q(activity_type__in=("exercise", "project", "review", "course", "other")),
                name="practice_activity_valid",
            ),
        ]

    def __str__(self):
        return f"{self.user_skill}: {self.duration_minutes} min"
