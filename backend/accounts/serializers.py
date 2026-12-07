from collections.abc import Mapping

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import User

PROFILE_FIELDS = ("first_name", "last_name", "job_title", "company", "bio")


class StrictFieldsMixin:
    def to_internal_value(self, data):
        allowed = {field.field_name for field in self.fields.values() if not field.read_only}
        if isinstance(data, Mapping) and data.keys() - allowed:
            raise serializers.ValidationError({"detail": "One or more fields cannot be submitted."})
        return super().to_internal_value(data)


class CredentialsSerializer(StrictFieldsMixin, serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(max_length=128, trim_whitespace=False, write_only=True)

    def validate_email(self, value):
        return User.objects.normalize_email(value)


class RegistrationSerializer(CredentialsSerializer):
    first_name = serializers.CharField(max_length=80)
    last_name = serializers.CharField(max_length=80)

    def validate(self, attributes):
        candidate = User(
            email=attributes["email"],
            first_name=attributes["first_name"],
            last_name=attributes["last_name"],
        )
        try:
            validate_password(attributes["password"], user=candidate)
        except DjangoValidationError as error:
            raise serializers.ValidationError({"password": error.messages}) from error
        return attributes


class ProfileSerializer(StrictFieldsMixin, serializers.ModelSerializer):
    access_category = serializers.CharField(read_only=True)
    account_status = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            *PROFILE_FIELDS,
            "date_joined",
            "last_login",
            "access_category",
            "account_status",
        )
        read_only_fields = ("id", "email", "date_joined", "last_login")
