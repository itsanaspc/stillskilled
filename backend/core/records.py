from collections.abc import Mapping
from datetime import UTC, datetime, time

from django.contrib.auth import get_user_model
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import serializers
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.pagination import PageNumberPagination


def lock_account(user):
    get_user_model().objects.select_for_update().only("pk").get(pk=user.pk)


class StrictFieldsMixin:
    def to_internal_value(self, data):
        allowed = {field.field_name for field in self.fields.values() if not field.read_only}
        if isinstance(data, Mapping) and data.keys() - allowed:
            raise serializers.ValidationError({"detail": "One or more fields cannot be submitted."})
        return super().to_internal_value(data)


class WorkspacePagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


class Conflict(APIException):
    status_code = 409
    default_code = "conflict"


class PastTimestampField(serializers.DateTimeField):
    def to_internal_value(self, data):
        try:
            date = parse_datetime(data) if isinstance(data, str) else data
        except ValueError:
            date = None
        if not isinstance(date, datetime) or timezone.is_naive(date):
            self.fail("invalid", format="ISO 8601 with a timezone offset")
        value = super().to_internal_value(data)
        if value > timezone.now():
            raise ValidationError("The date and time cannot be in the future.")
        return value


def start_of_day(day):
    return datetime.combine(day, time.min, tzinfo=UTC)


@transaction.atomic
def create_for_active_skill(queryset, user_skill_id, save):
    # Serialize new logs/evidence with archive changes on their parent row.
    user_skill = get_object_or_404(queryset.select_for_update(of=("self",)), pk=user_skill_id)
    if user_skill.is_archived:
        raise Conflict("Restore this skill before adding new records.")
    return save(user_skill=user_skill)
