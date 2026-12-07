from rest_framework import serializers

from core.records import PastTimestampField, StrictFieldsMixin
from skills.models import UserSkill
from skills.selectors import owned_skills

from .models import PracticeLog


class PracticeSerializer(StrictFieldsMixin, serializers.ModelSerializer):
    user_skill = serializers.PrimaryKeyRelatedField(read_only=True)
    skill_name = serializers.CharField(source="user_skill.skill.name", read_only=True)
    practised_at = PastTimestampField()
    duration_minutes = serializers.IntegerField(min_value=1, max_value=480)
    notes = serializers.CharField(max_length=2000, required=False, allow_blank=True)
    difficulty = serializers.IntegerField(min_value=1, max_value=5, required=False, allow_null=True)
    confidence = serializers.IntegerField(min_value=1, max_value=5, required=False, allow_null=True)

    class Meta:
        model = PracticeLog
        fields = (
            "id",
            "user_skill",
            "skill_name",
            "practised_at",
            "duration_minutes",
            "activity_type",
            "notes",
            "difficulty",
            "confidence",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")


class LogPracticeSerializer(PracticeSerializer):
    user_skill = serializers.PrimaryKeyRelatedField(queryset=UserSkill.objects.none())

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["user_skill"].queryset = owned_skills(self.context["request"].user)


class PracticeFilters(serializers.Serializer):
    skill = serializers.IntegerField(min_value=1, required=False)
    from_date = serializers.DateField(required=False)
    to_date = serializers.DateField(required=False)

    def validate(self, data):
        if "from_date" in data and "to_date" in data and data["from_date"] > data["to_date"]:
            raise serializers.ValidationError(
                {"to_date": "End date must be on or after the start date."}
            )
        return data
