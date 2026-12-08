import unicodedata

from django.conf import settings
from django.db import models
from django.db.models import Q


def normalize_name(name):
    return " ".join(unicodedata.normalize("NFKC", name).split()).casefold()


class Timestamps(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class SkillCategory(Timestamps):
    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=80, unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("name",)

    def __str__(self):
        return self.name


class Skill(Timestamps):
    class Source(models.TextChoices):
        SYSTEM = "system", "System catalogue"
        PRIVATE = "private", "Private custom"

    name = models.CharField(max_length=100)
    normalized_name = models.CharField(max_length=300, editable=False)
    description = models.TextField(blank=True)
    category = models.ForeignKey(SkillCategory, on_delete=models.PROTECT, related_name="skills")
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="custom_skills",
    )
    source = models.CharField(max_length=10, choices=Source.choices)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("normalized_name", "pk")
        constraints = [
            models.CheckConstraint(
                condition=Q(source="system", owner__isnull=True)
                | Q(source="private", owner__isnull=False),
                name="skill_source_matches_owner",
            ),
            models.UniqueConstraint(
                fields=("normalized_name",),
                condition=Q(source="system"),
                name="skill_system_name_uniq",
            ),
            models.UniqueConstraint(
                fields=("owner", "normalized_name"),
                condition=Q(source="private"),
                name="skill_private_name_uniq",
            ),
        ]
        indexes = [models.Index(fields=("category", "is_active"), name="skill_category_active_idx")]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.normalized_name = normalize_name(self.name)
        if kwargs.get("update_fields") is not None and "name" in kwargs["update_fields"]:
            kwargs["update_fields"] = {*kwargs["update_fields"], "normalized_name"}
        return super().save(*args, **kwargs)


class Proficiency(models.IntegerChoices):
    BEGINNER = 1, "Beginner"
    DEVELOPING = 2, "Developing"
    INTERMEDIATE = 3, "Intermediate"
    ADVANCED = 4, "Advanced"
    EXPERT = 5, "Expert"


class UserSkill(Timestamps):
    class Priority(models.TextChoices):
        LOW = "low", "Low"
        NORMAL = "normal", "Normal"
        HIGH = "high", "High"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="tracked_skills"
    )
    skill = models.ForeignKey(Skill, on_delete=models.RESTRICT, related_name="trackers")
    proficiency = models.PositiveSmallIntegerField(
        choices=Proficiency.choices, null=True, blank=True
    )
    priority = models.CharField(max_length=8, choices=Priority.choices, default=Priority.NORMAL)
    objective = models.CharField(max_length=500, blank=True)
    notes = models.TextField(blank=True)
    added_at = models.DateTimeField(auto_now_add=True)
    is_archived = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("user", "skill"), name="user_skill_membership_uniq"),
            models.CheckConstraint(
                condition=Q(proficiency__isnull=True) | Q(proficiency__range=(1, 5)),
                name="user_skill_proficiency_range",
            ),
            models.CheckConstraint(
                condition=Q(priority__in=("low", "normal", "high")),
                name="user_skill_priority_valid",
            ),
        ]
        indexes = [
            models.Index(
                fields=("user", "is_archived", "added_at"), name="user_skill_status_date_idx"
            )
        ]

    def __str__(self):
        return f"{self.user_id}: {self.skill}"


class CompetencyEvidence(models.Model):
    class Source(models.TextChoices):
        SELF_REPORTED = "self_reported", "Self-reported"
        ASSESSMENT = "assessment", "Assessment"

    user_skill = models.ForeignKey(UserSkill, on_delete=models.CASCADE, related_name="evidence")
    assessment_result = models.OneToOneField(
        "assessments.AssessmentResult",
        null=True,
        blank=True,
        on_delete=models.RESTRICT,
        related_name="evidence",
    )
    source = models.CharField(max_length=16, choices=Source.choices)
    value = models.PositiveSmallIntegerField()
    measured_at = models.DateTimeField()
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-measured_at", "-pk")
        indexes = [
            models.Index(fields=("user_skill", "-measured_at"), name="evidence_skill_measured_idx")
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(source="self_reported", value__range=(1, 5))
                | Q(source="assessment", value__range=(0, 100)),
                name="evidence_value_matches_source",
            ),
            models.CheckConstraint(
                condition=Q(source="self_reported", assessment_result__isnull=True)
                | Q(source="assessment", assessment_result__isnull=False),
                name="evidence_requires_assessment_result",
            ),
        ]

    def __str__(self):
        return f"{self.get_source_display()}: {self.value}"
