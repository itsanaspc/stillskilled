from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator, URLValidator
from django.db import models, transaction
from django.db.models import Q

from assessments.models import Difficulty
from skills.models import Skill, Timestamps, UserSkill


class Format(models.TextChoices):
    READING = "reading", "Reading"
    VIDEO = "video", "Video tutorials"
    PRACTICE = "practice", "Practical exercises"
    REVISION = "revision", "Revision"
    ASSESSMENT = "assessment", "Assessments"


def weekdays():
    return [0, 1, 2, 3, 4]


def validate_timezone(value):
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValidationError("Enter an IANA timezone such as Asia/Kolkata.") from exc


def validate_resource_url(value):
    URLValidator(schemes=["https"])(value)
    link = urlsplit(value)
    host = link.hostname or ""
    if (
        link.username
        or link.password
        or ":" in link.netloc
        or not host.rstrip(".").rsplit(".", 1)[-1][:1].isalpha()
        or (
            "." not in host
            or host.rstrip(".").endswith((".local", ".localhost", ".internal", ".invalid"))
        )
    ):
        raise ValidationError("Enter a public HTTPS link without embedded credentials or port.")


class Preference(Timestamps):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    enabled = models.BooleanField(default=True)
    daily_minutes = models.PositiveSmallIntegerField(
        default=30,
        validators=[
            MinValueValidator(5),
            MaxValueValidator(240),
        ],
    )
    days = models.JSONField(default=weekdays)
    timezone = models.CharField(max_length=64, default="UTC", validators=[validate_timezone])
    practice_minutes = models.PositiveSmallIntegerField(
        default=15,
        validators=[
            MinValueValidator(5),
            MaxValueValidator(120),
        ],
    )
    max_activities = models.PositiveSmallIntegerField(
        default=2,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(8),
        ],
    )
    difficulty = models.CharField(max_length=16, choices=Difficulty.choices, blank=True)
    formats = models.JSONField(default=list, blank=True)
    feedback_reset_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(
                    daily_minutes__range=(5, 240),
                    practice_minutes__range=(5, 120),
                    max_activities__range=(1, 8),
                ),
                name="learning_preference_limits",
            )
        ]


class Goal(models.Model):
    preference = models.ForeignKey(Preference, on_delete=models.CASCADE, related_name="goals")
    user_skill = models.ForeignKey(UserSkill, on_delete=models.CASCADE)
    objective = models.CharField(max_length=500, blank=True)
    target_date = models.DateField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("preference", "user_skill"),
                name="learning_unique_goal",
            )
        ]

    def __str__(self):
        return f"Learning goal for tracked skill {self.user_skill_id}"


class Topic(models.Model):
    skill = models.ForeignKey(Skill, on_delete=models.CASCADE)
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=100)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("skill", "slug"), name="learning_unique_topic")
        ]

    def __str__(self):
        return f"{self.skill.name}: {self.name}"


class GraphLock(models.Model):
    name = models.CharField(max_length=30, unique=True)

    def __str__(self):
        return self.name


class Prerequisite(models.Model):
    skill = models.ForeignKey(Skill, on_delete=models.CASCADE, related_name="+")
    requires_skill = models.ForeignKey(Skill, on_delete=models.CASCADE, related_name="+")
    topic = models.ForeignKey(
        Topic, null=True, blank=True, on_delete=models.CASCADE, related_name="+"
    )
    requires_topic = models.ForeignKey(
        Topic,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="+",
    )
    optional = models.BooleanField(default=False)
    reason = models.CharField(max_length=240)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(topic__isnull=True, requires_topic__isnull=True)
                | Q(topic__isnull=False, requires_topic__isnull=False),
                name="learning_graph_matching_nodes",
            ),
            models.UniqueConstraint(
                fields=("skill", "requires_skill"),
                condition=Q(topic__isnull=True),
                name="learning_unique_skill_edge",
            ),
            models.UniqueConstraint(
                fields=("topic", "requires_topic"),
                condition=Q(topic__isnull=False),
                name="learning_unique_topic_edge",
            ),
        ]

    def __str__(self):
        return f"Prerequisite {self.requires_topic_id or self.requires_skill_id} for {self.topic_id or self.skill_id}"

    @transaction.atomic
    def save(self, *args, **kwargs):
        GraphLock.objects.select_for_update().get_or_create(name="prerequisites")
        self.full_clean()
        return super().save(*args, **kwargs)

    def clean(self):
        if not self.skill_id or not self.requires_skill_id:
            return
        if bool(self.topic_id) != bool(self.requires_topic_id):
            raise ValidationError("Choose two topics or two skills.")
        if self.topic_id and (
            self.topic.skill_id != self.skill_id
            or self.requires_topic.skill_id != self.requires_skill_id
        ):
            raise ValidationError("Topics must belong to their selected skills.")
        if Skill.objects.filter(
            pk__in=[self.skill_id, self.requires_skill_id], owner__isnull=False
        ).exists():
            raise ValidationError("Prerequisites must use catalogue skills.")
        fields = (
            ("topic_id", "requires_topic_id")
            if self.topic_id
            else ("skill_id", "requires_skill_id")
        )
        source, target = (getattr(self, field) for field in fields)
        if source == target:
            raise ValidationError("A prerequisite must point to a different skill or topic.")
        if self.optional:
            return
        edges = {}
        rows = (
            type(self)
            .objects.filter(optional=False, topic__isnull=not self.topic_id)
            .exclude(pk=self.pk)
        )
        for start, end in rows.values_list(*fields):
            edges.setdefault(start, set()).add(end)
        pending, visited = [target], set()
        while pending:
            node = pending.pop()
            if node == source:
                raise ValidationError("This required prerequisite would create a cycle.")
            if node not in visited:
                visited.add(node)
                pending.extend(edges.get(node, ()))


class Content(Timestamps):
    slug = models.SlugField(max_length=110, unique=True)
    title = models.CharField(max_length=160)
    topic = models.ForeignKey(Topic, on_delete=models.PROTECT)
    objective = models.CharField(max_length=240)
    difficulty = models.CharField(max_length=16, choices=Difficulty.choices)
    minutes = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(240)]
    )
    active = models.BooleanField(default=True)

    class Meta:
        abstract = True

    def __str__(self):
        return self.title

    def clean(self):
        if self.topic_id and self.topic.skill.owner_id:
            raise ValidationError({"topic": "Use a topic belonging to a catalogue skill."})


class Resource(Content):
    class Verification(models.TextChoices):
        REVIEW = "needs_review", "Needs review"
        VERIFIED = "verified", "Editorially verified"

    description = models.TextField()
    provider = models.CharField(max_length=100)
    url = models.URLField(max_length=500, validators=[validate_resource_url])
    format = models.CharField(max_length=12, choices=Format.choices)
    language = models.CharField(max_length=16, default="en")
    access = models.CharField(max_length=100, default="Public documentation; access may change")
    verification = models.CharField(
        max_length=16, choices=Verification.choices, default=Verification.REVIEW
    )
    reviewed_on = models.DateField(null=True, blank=True)

    def clean(self):
        super().clean()
        if self.verification == self.Verification.VERIFIED and not self.reviewed_on:
            raise ValidationError({"reviewed_on": "Enter the date the material was reviewed."})


class ActivityTemplate(Content):
    instructions = models.TextField()
    completion = models.TextField()
    resource = models.ForeignKey(Resource, null=True, blank=True, on_delete=models.SET_NULL)


class Plan(Timestamps):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    day = models.DateField()
    timezone = models.CharField(max_length=64)
    budget = models.PositiveSmallIntegerField()
    max_activities = models.PositiveSmallIntegerField()
    policy = models.CharField(max_length=40)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("user", "day"), name="learning_unique_plan_day")
        ]


class Item(Timestamps):
    class State(models.TextChoices):
        PLANNED = "planned", "Planned"
        STARTED = "in_progress", "In progress"
        COMPLETED = "completed", "Completed"
        SKIPPED = "skipped", "Skipped"
        RESCHEDULED = "rescheduled", "Rescheduled"
        CANCELLED = "cancelled", "Cancelled"

    plan = models.ForeignKey(Plan, on_delete=models.CASCADE, related_name="items")
    user_skill = models.ForeignKey(UserSkill, on_delete=models.CASCADE)
    key = models.CharField(max_length=150)
    recommendation = models.JSONField()
    state = models.CharField(max_length=16, choices=State.choices, default=State.PLANNED)
    minutes = models.PositiveSmallIntegerField()
    actual_minutes = models.PositiveSmallIntegerField(null=True)
    practice_log = models.OneToOneField(
        "practice.PracticeLog", null=True, on_delete=models.SET_NULL
    )
    started_at = models.DateTimeField(null=True)
    completed_at = models.DateTimeField(null=True)
    successor = models.OneToOneField("self", null=True, on_delete=models.SET_NULL)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("plan", "key"),
                condition=Q(
                    state__in=("planned", "in_progress", "completed", "skipped", "rescheduled")
                ),
                name="learning_unique_day_item",
            ),
            models.CheckConstraint(
                condition=Q(minutes__range=(1, 240)), name="learning_item_minutes"
            ),
            models.CheckConstraint(
                condition=Q(actual_minutes__isnull=True) | Q(actual_minutes__range=(1, 480)),
                name="learning_item_actual_minutes",
            ),
            models.CheckConstraint(
                condition=Q(
                    state__in=(
                        "planned",
                        "in_progress",
                        "completed",
                        "skipped",
                        "rescheduled",
                        "cancelled",
                    )
                ),
                name="learning_item_state_valid",
            ),
            models.CheckConstraint(
                condition=Q(state="completed", completed_at__isnull=False)
                | (~Q(state="completed") & Q(completed_at__isnull=True)),
                name="learning_item_completion_valid",
            ),
        ]


class Event(models.Model):
    class Feedback(models.TextChoices):
        HELPFUL = "helpful", "Helpful"
        NOT_HELPFUL = "not_helpful", "Not helpful"
        TOO_EASY = "too_easy", "Too easy"
        TOO_DIFFICULT = "too_difficult", "Too difficult"
        FAMILIAR = "already_familiar", "Already familiar"
        IRRELEVANT = "not_relevant", "Not relevant"
        FORMAT = "another_format", "Prefer another format"

    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name="events")
    action = models.CharField(max_length=24)
    value = models.CharField(max_length=24, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=("item", "action", "-created_at"), name="learning_item_event_idx")
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("item",),
                condition=Q(action="complete"),
                name="learning_unique_completion_event",
            ),
        ]

    def __str__(self):
        return f"{self.action} for learning activity {self.item_id}"
