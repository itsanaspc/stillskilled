from rest_framework import serializers

from assessments.serializers import result_summary
from core.records import PastTimestampField, StrictFieldsMixin

from .models import CompetencyEvidence, Skill, SkillCategory, UserSkill, normalize_name
from .selectors import available_skills, days_since


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = SkillCategory
        fields = ("id", "name", "slug", "description", "is_active")


class SkillSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)

    class Meta:
        model = Skill
        fields = ("id", "name", "description", "category", "source", "is_active")


class CustomSkillSerializer(StrictFieldsMixin, serializers.Serializer):
    name = serializers.CharField(max_length=100)
    description = serializers.CharField(max_length=2000, required=False, allow_blank=True)
    category = serializers.PrimaryKeyRelatedField(
        queryset=SkillCategory.objects.filter(is_active=True)
    )

    def validate_name(self, name):
        if not 1 <= len(normalize_name(name)) <= 300:
            raise serializers.ValidationError("Enter a valid skill name.")
        return " ".join(name.split())


class PortfolioSerializer(serializers.ModelSerializer):
    skill = SkillSerializer(read_only=True)
    last_practised_at = serializers.DateTimeField(read_only=True)
    practice_minutes = serializers.IntegerField(read_only=True)
    practice_sessions = serializers.IntegerField(read_only=True)
    days_since_practice = serializers.SerializerMethodField()
    has_assessment_evidence = serializers.BooleanField(read_only=True)

    class Meta:
        model = UserSkill
        fields = (
            "id",
            "skill",
            "proficiency",
            "priority",
            "objective",
            "notes",
            "is_archived",
            "added_at",
            "updated_at",
            "last_practised_at",
            "days_since_practice",
            "practice_minutes",
            "practice_sessions",
            "has_assessment_evidence",
        )

    def get_days_since_practice(self, tracked):
        return days_since(tracked.last_practised_at)


class PortfolioEditSerializer(StrictFieldsMixin, serializers.ModelSerializer):
    notes = serializers.CharField(max_length=2000, required=False, allow_blank=True)

    class Meta:
        model = UserSkill
        fields = ("proficiency", "priority", "objective", "notes")


class TrackSkillSerializer(PortfolioEditSerializer):
    skill = serializers.PrimaryKeyRelatedField(queryset=Skill.objects.none())

    class Meta(PortfolioEditSerializer.Meta):
        fields = ("skill", *PortfolioEditSerializer.Meta.fields)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["skill"].queryset = available_skills(self.context["request"].user)


class EvidenceSerializer(serializers.ModelSerializer):
    assessment = serializers.SerializerMethodField()

    class Meta:
        model = CompetencyEvidence
        fields = ("id", "source", "value", "measured_at", "notes", "created_at", "assessment")

    def get_assessment(self, evidence):
        return result_summary(evidence.assessment_result) if evidence.assessment_result_id else None


class ReportEvidenceSerializer(StrictFieldsMixin, serializers.Serializer):
    value = serializers.IntegerField(min_value=1, max_value=5)
    measured_at = PastTimestampField()
    notes = serializers.CharField(max_length=2000, required=False, allow_blank=True)

    def create(self, validated_data):
        return CompetencyEvidence.objects.create(
            source=CompetencyEvidence.Source.SELF_REPORTED, **validated_data
        )
