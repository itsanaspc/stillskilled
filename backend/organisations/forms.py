from django.core.validators import URLValidator
from rest_framework import serializers

from assessments.models import Difficulty

from .models import Assignment, Organisation, RequirementVersion, Role


class Input(serializers.Serializer):
    def to_internal_value(self, data):
        if hasattr(data, "keys") and data.keys() - self.fields.keys():
            raise serializers.ValidationError(
                {"non_field_errors": ["The request contains unsupported fields."]}
            )
        return super().to_internal_value(data)


def optional_text(max_length):
    return serializers.CharField(max_length=max_length, required=False, allow_blank=True)


def optional_id():
    return serializers.IntegerField(
        min_value=1, max_value=2**63 - 1, required=False, allow_null=True
    )


class OrganisationInput(Input):
    name = serializers.CharField(max_length=120)
    slug = serializers.SlugField(max_length=80)
    kind = serializers.ChoiceField(choices=Organisation.Kind.choices)
    description = optional_text(1500)
    industry = optional_text(100)
    website = serializers.URLField(
        max_length=200,
        allow_blank=True,
        required=False,
        validators=[URLValidator(schemes=["http", "https"])],
    )
    manager_requirements = serializers.BooleanField(required=False)

    def validate_slug(self, value):
        return value.lower()


class NameInput(Input):
    name = serializers.CharField(max_length=120)
    description = optional_text(1500)


class TeamInput(NameInput):
    department = optional_text(100)


class LinkInput(Input):
    member = serializers.IntegerField(min_value=1, max_value=2**63 - 1)


class MembershipInput(Input):
    role = serializers.ChoiceField(choices=[Role.ADMIN, Role.MANAGER, Role.MEMBER])


class ActivateInput(Input):
    identity_confirmed = serializers.BooleanField()

    def validate_identity_confirmed(self, value):
        if not value:
            raise serializers.ValidationError(
                "Confirm the intended person's identity independently before activation."
            )
        return value


class InvitationInput(MembershipInput):
    email = serializers.EmailField(max_length=254)
    team = optional_id()
    expires_hours = serializers.IntegerField(min_value=1, max_value=168, default=72)


class AcceptInput(Input):
    token = serializers.RegexField(r"^[A-Za-z0-9_-]{43}$", max_length=43, trim_whitespace=False)


class RequirementVersionInput(Input):
    topics = serializers.ListField(
        child=serializers.CharField(max_length=80), max_length=20, required=False
    )
    difficulty = serializers.ChoiceField(choices=Difficulty.choices)
    minimum_score = serializers.IntegerField(min_value=1, max_value=100)
    minimum_coverage = serializers.IntegerField(min_value=1, max_value=100)
    maximum_age_days = serializers.IntegerField(min_value=1, max_value=3650)
    reassess_days = serializers.IntegerField(min_value=1, max_value=3650)
    priority = serializers.ChoiceField(choices=RequirementVersion.Priority.choices)
    target_date = serializers.DateField(required=False, allow_null=True)

    def validate_topics(self, topics):
        return sorted(set(topic.casefold().strip() for topic in topics))


class RequirementInput(RequirementVersionInput):
    skill = serializers.IntegerField(min_value=1, max_value=2**63 - 1)
    team = optional_id()
    job_role = optional_id()

    def validate(self, data):
        if data.get("team") and data.get("job_role"):
            raise serializers.ValidationError("Choose a team or a job role.")
        return data


class AssignmentInput(LinkInput):
    kind = serializers.ChoiceField(choices=Assignment.Kind.choices)
    requirement = serializers.IntegerField(min_value=1, max_value=2**63 - 1)
    team = optional_id()
    assessment_version = optional_id()
    activity = optional_id()
    resource = optional_id()
    due_date = serializers.DateField(required=False, allow_null=True)
    note = optional_text(500)


class EvidenceInput(Input):
    result = serializers.IntegerField(min_value=1, max_value=2**63 - 1)


def validated(form, request, **kwargs):
    serializer = form(data=request.data, **kwargs)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data
