import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q

from assessments.models import Difficulty
from skills.models import Timestamps


class Role(models.TextChoices):
    OWNER = "owner", "Owner"
    ADMIN = "admin", "Administrator"
    MANAGER = "manager", "Team manager"
    MEMBER = "member", "Member"


class MembershipState(models.TextChoices):
    PENDING = "pending", "Awaiting identity confirmation"
    ACTIVE = "active", "Active"
    REMOVED = "removed", "Removed"


class Organisation(Timestamps):
    class Kind(models.TextChoices):
        COMPANY = "company", "Company"
        EDUCATION = "education", "Educational institution"
        TRAINING = "training", "Training centre"
        STARTUP = "startup", "Startup"
        OTHER = "other", "Other"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    slug = models.SlugField(max_length=80, unique=True)
    name = models.CharField(max_length=120)
    kind = models.CharField(max_length=16, choices=Kind.choices)
    description = models.TextField(blank=True)
    industry = models.CharField(max_length=100, blank=True)
    website = models.URLField(blank=True)
    manager_requirements = models.BooleanField(default=False)
    archived_at = models.DateTimeField(null=True)

    def __str__(self):
        return self.name


class Membership(Timestamps):
    organisation = models.ForeignKey(
        Organisation, on_delete=models.PROTECT, related_name="memberships"
    )
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    role = models.CharField(max_length=12, choices=Role.choices, default=Role.MEMBER)
    state = models.CharField(
        max_length=12, choices=MembershipState.choices, default=MembershipState.PENDING
    )
    activated_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("organisation", "user"), name="org_member_unique"),
            models.UniqueConstraint(
                fields=("organisation",), condition=Q(role="owner"), name="org_one_owner"
            ),
            models.CheckConstraint(
                condition=Q(role__in=Role.values, state__in=MembershipState.values),
                name="org_member_choices",
            ),
            models.CheckConstraint(
                condition=~Q(role="owner") | Q(state="active"), name="org_owner_active"
            ),
        ]
        indexes = [models.Index(fields=("user", "state"), name="org_member_user_state")]

    def __str__(self):
        return f"Membership {self.pk}"


class Team(Timestamps):
    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="teams")
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    department = models.CharField(max_length=100, blank=True)
    archived_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                models.functions.Lower("name"), "organisation", name="org_team_name_unique"
            )
        ]

    def __str__(self):
        return self.name


class TeamMembership(Timestamps):
    team = models.ForeignKey(Team, on_delete=models.PROTECT, related_name="memberships")
    member = models.ForeignKey(
        Membership, on_delete=models.PROTECT, related_name="team_memberships"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("team", "member"), name="org_team_member_unique")
        ]

    def __str__(self):
        return f"Team {self.team_id}, member {self.member_id}"


class Invitation(Timestamps):
    organisation = models.ForeignKey(
        Organisation, on_delete=models.PROTECT, related_name="invitations"
    )
    team = models.ForeignKey(Team, null=True, on_delete=models.PROTECT)
    email = models.EmailField(max_length=254)
    role = models.CharField(max_length=12, choices=Role.choices)
    token_hash = models.CharField(max_length=64, unique=True, editable=False)
    expires_at = models.DateTimeField()
    accepted_at = models.DateTimeField(null=True)
    revoked_at = models.DateTimeField(null=True)
    accepted_member = models.ForeignKey(Membership, null=True, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(role__in=("admin", "manager", "member")), name="org_invite_role"
            ),
            models.CheckConstraint(
                condition=Q(accepted_at__isnull=True, accepted_member__isnull=True)
                | Q(
                    accepted_at__isnull=False,
                    accepted_member__isnull=False,
                    revoked_at__isnull=True,
                ),
                name="org_invite_claim_state",
            ),
        ]
        indexes = [models.Index(fields=("organisation", "-created_at"), name="org_invite_recent")]

    def __str__(self):
        return f"Invitation {self.pk}"


class JobRole(Timestamps):
    organisation = models.ForeignKey(
        Organisation, on_delete=models.PROTECT, related_name="job_roles"
    )
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    archived_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                models.functions.Lower("name"), "organisation", name="org_job_name_unique"
            )
        ]

    def __str__(self):
        return self.name


class MemberJobRole(Timestamps):
    member = models.ForeignKey(Membership, on_delete=models.PROTECT, related_name="job_roles")
    job_role = models.ForeignKey(JobRole, on_delete=models.PROTECT, related_name="memberships")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("member", "job_role"), name="org_member_job_unique")
        ]

    def __str__(self):
        return f"Job role {self.job_role_id}, member {self.member_id}"


class Requirement(Timestamps):
    organisation = models.ForeignKey(
        Organisation, on_delete=models.PROTECT, related_name="requirements"
    )
    skill = models.ForeignKey("skills.Skill", on_delete=models.PROTECT)
    team = models.ForeignKey(Team, null=True, on_delete=models.PROTECT)
    job_role = models.ForeignKey(JobRole, null=True, on_delete=models.PROTECT)
    archived_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(team__isnull=True) | Q(job_role__isnull=True),
                name="org_requirement_one_scope",
            )
        ]
        indexes = [
            models.Index(fields=("organisation", "archived_at"), name="org_requirement_active")
        ]

    def __str__(self):
        return f"Requirement {self.pk}"


class RequirementVersion(Timestamps):
    class Priority(models.TextChoices):
        ESSENTIAL = "essential", "Essential"
        IMPORTANT = "important", "Important"
        DEVELOPMENT = "development", "Development"

    requirement = models.ForeignKey(Requirement, on_delete=models.PROTECT, related_name="versions")
    number = models.PositiveIntegerField()
    topics = models.JSONField(default=list)
    difficulty = models.CharField(max_length=16, choices=Difficulty.choices)
    minimum_score = models.PositiveSmallIntegerField(default=70)
    minimum_coverage = models.PositiveSmallIntegerField(default=100)
    maximum_age_days = models.PositiveSmallIntegerField(default=90)
    reassess_days = models.PositiveSmallIntegerField(default=60)
    priority = models.CharField(max_length=16, choices=Priority.choices, default=Priority.IMPORTANT)
    target_date = models.DateField(null=True)

    class Meta:
        ordering = ("-number",)
        constraints = [
            models.UniqueConstraint(
                fields=("requirement", "number"), name="org_requirement_version_unique"
            ),
            models.CheckConstraint(
                condition=Q(
                    number__gte=1,
                    minimum_score__range=(1, 100),
                    minimum_coverage__range=(1, 100),
                    maximum_age_days__range=(1, 3650),
                    reassess_days__range=(1, 3650),
                    difficulty__in=Difficulty.values,
                ),
                name="org_requirement_thresholds",
            ),
        ]

    def __str__(self):
        return f"Requirement {self.requirement_id}, version {self.number}"


class EvidenceGrant(Timestamps):
    member = models.ForeignKey(Membership, on_delete=models.PROTECT, related_name="evidence_grants")
    result = models.ForeignKey("assessments.AssessmentResult", on_delete=models.CASCADE)
    revoked_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("member", "result"), name="org_evidence_grant_unique")
        ]

    def __str__(self):
        return f"Evidence grant {self.pk}"


class Assignment(Timestamps):
    class Kind(models.TextChoices):
        REVIEW = "review", "Review a skill"
        ASSESSMENT = "assessment", "Complete a published assessment"
        PRACTICE = "practice", "Complete a reviewed practice activity"
        RESOURCE = "resource", "Review a learning resource"
        REASSESS = "reassess", "Reassess a skill"

    member = models.ForeignKey(Membership, on_delete=models.PROTECT, related_name="assignments")
    requirement_version = models.ForeignKey(RequirementVersion, on_delete=models.PROTECT)
    team = models.ForeignKey(Team, null=True, on_delete=models.PROTECT)
    kind = models.CharField(max_length=16, choices=Kind.choices)
    assessment_version = models.ForeignKey(
        "assessments.AssessmentVersion", null=True, on_delete=models.PROTECT
    )
    activity = models.ForeignKey("learning.ActivityTemplate", null=True, on_delete=models.PROTECT)
    resource = models.ForeignKey("learning.Resource", null=True, on_delete=models.PROTECT)
    due_date = models.DateField(null=True)
    note = models.CharField(max_length=500, blank=True)
    self_reported_at = models.DateTimeField(null=True)
    cancelled_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(
                    kind__in=("assessment", "reassess"),
                    assessment_version__isnull=False,
                    activity__isnull=True,
                    resource__isnull=True,
                    self_reported_at__isnull=True,
                )
                | Q(
                    kind="review",
                    assessment_version__isnull=True,
                    activity__isnull=True,
                    resource__isnull=True,
                )
                | Q(
                    kind="practice",
                    assessment_version__isnull=True,
                    activity__isnull=False,
                    resource__isnull=True,
                )
                | Q(
                    kind="resource",
                    assessment_version__isnull=True,
                    activity__isnull=True,
                    resource__isnull=False,
                ),
                name="org_assignment_target",
            ),
        ]
        indexes = [
            models.Index(fields=("member", "-created_at"), name="org_member_assignment_recent")
        ]

    def __str__(self):
        return f"Assignment {self.pk}"


class AuditEvent(models.Model):
    organisation = models.ForeignKey(
        Organisation, on_delete=models.PROTECT, related_name="audit_events"
    )
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    event = models.CharField(max_length=40)
    object_id = models.CharField(max_length=50, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=("organisation", "-created_at"), name="org_audit_recent")]

    def __str__(self):
        return self.event
