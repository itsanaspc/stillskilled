from datetime import timedelta

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import Throttled, ValidationError
from rest_framework.response import Response

from core.api import PrivateResponseView
from core.rate_limit import consume_attempt
from core.records import StrictFieldsMixin, WorkspacePagination
from skills.models import UserSkill

from .engine import POLICY, active_tracks, local_day, preferences, recommend, topic_evidence
from .models import Event, Format, Goal, Item, Plan, Preference, Resource, validate_timezone
from .planning import availability, dates_for, generate, lock_account, progress, update_item


class GoalInput(StrictFieldsMixin, serializers.Serializer):
    user_skill = serializers.IntegerField(min_value=1, max_value=2**63 - 1)
    objective = serializers.CharField(max_length=500, allow_blank=True)
    target_date = serializers.DateField(allow_null=True)


class PreferenceInput(StrictFieldsMixin, serializers.ModelSerializer):
    days = serializers.ListField(
        child=serializers.IntegerField(min_value=0, max_value=6), min_length=1, max_length=7
    )
    formats = serializers.ListField(
        child=serializers.ChoiceField(Format.choices), max_length=len(Format.choices)
    )
    goals = GoalInput(many=True, max_length=50)

    class Meta:
        model = Preference
        fields = (
            "enabled",
            "daily_minutes",
            "days",
            "timezone",
            "practice_minutes",
            "max_activities",
            "difficulty",
            "formats",
            "goals",
        )

    def validate_days(self, value):
        return sorted(set(value))

    def validate_formats(self, value):
        return list(dict.fromkeys(value))

    def validate_timezone(self, value):
        try:
            validate_timezone(value)
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages) from exc
        return value

    def validate_goals(self, goals):
        ids = {row["user_skill"] for row in goals}
        found = UserSkill.objects.filter(
            pk__in=ids, user=self.context["user"], is_archived=False
        ).count()
        if len(ids) != len(goals) or found != len(ids):
            raise ValidationError("Choose distinct active skills from your workspace.")
        return goals


class DayInput(StrictFieldsMixin, serializers.Serializer):
    date = serializers.DateField(required=False)


class GenerateInput(DayInput):
    weekly = serializers.BooleanField(default=False)
    regenerate = serializers.BooleanField(default=False)


class SkillInput(serializers.Serializer):
    skill = serializers.IntegerField(required=False, min_value=1, max_value=2**63 - 1)


class CompletionInput(StrictFieldsMixin, serializers.Serializer):
    actual_minutes = serializers.IntegerField(required=False, min_value=1, max_value=480)
    practice_log = serializers.IntegerField(required=False, min_value=1, max_value=2**63 - 1)


class RescheduleInput(StrictFieldsMixin, serializers.Serializer):
    date = serializers.DateField()


class FeedbackInput(StrictFieldsMixin, serializers.Serializer):
    value = serializers.ChoiceField(Event.Feedback.choices)


class EmptyInput(StrictFieldsMixin, serializers.Serializer):
    pass


def validate(form):
    form.is_valid(raise_exception=True)
    return form.validated_data


def preference_data(preference):
    data = {key: getattr(preference, key) for key in PreferenceInput.Meta.fields if key != "goals"}
    return {
        **data,
        "goals": list(
            preference.goals.filter(user_skill__is_archived=False).values(
                "user_skill",
                "objective",
                "target_date",
            )
        )
        if preference.pk
        else [],
        "today": local_day(preference).isoformat(),
    }


def item_data(item, available):
    return {
        "id": item.pk,
        "date": item.plan.day,
        "state": item.state,
        "recommendation": item.recommendation
        if available
        else {
            key: value
            for key, value in item.recommendation.items()
            if key not in ("url", "assessment")
        },
        "available": available,
        "actual_minutes": item.actual_minutes,
        "started_at": item.started_at,
        "completed_at": item.completed_at,
    }


def plan_data(plan, available):
    items = list(plan.items.all())
    return {
        "id": plan.pk,
        "date": plan.day,
        "timezone": plan.timezone,
        "budget": plan.budget,
        "max_activities": plan.max_activities,
        "policy": plan.policy,
        "items": [item_data(item, item.pk in available) for item in items],
    }


def plan_results(rows):
    rows = list(rows)
    available = availability([item for plan in rows for item in plan.items.all()])
    return [plan_data(plan, available) for plan in rows]


def plans(user):
    return (
        Plan.objects.filter(user=user)
        .prefetch_related(
            Prefetch(
                "items",
                queryset=Item.objects.select_related("user_skill__skill__category").order_by("pk"),
            )
        )
        .order_by("day")
    )


class LearningView(PrivateResponseView):
    def page(self, rows, render=lambda row: row):
        paginator = WorkspacePagination()
        page = paginator.paginate_queryset(rows, self.request, view=self)
        return paginator.get_paginated_response([render(row) for row in page])

    def track_id(self):
        track = validate(SkillInput(data=self.request.query_params)).get("skill")
        if track is not None:
            get_object_or_404(UserSkill, user=self.request.user, pk=track)
        return track


class PreferencesView(LearningView):
    def get(self, request):
        return Response(preference_data(preferences(request.user)))

    @transaction.atomic
    def patch(self, request):
        lock_account(request.user)
        data = validate(
            PreferenceInput(data=request.data, partial=True, context={"user": request.user})
        )
        goals = data.pop("goals", None)
        preference, _ = Preference.objects.update_or_create(user=request.user, defaults=data)
        if goals is not None:
            preference.goals.exclude(
                user_skill_id__in=[row["user_skill"] for row in goals]
            ).delete()
            for row in goals:
                track_id = row.pop("user_skill")
                Goal.objects.update_or_create(
                    preference=preference, user_skill_id=track_id, defaults=row
                )
        return Response(preference_data(preference))


class RecommendationsView(LearningView):
    def get(self, request):
        return self.page(
            recommend(request.user, preferences(request.user), track_id=self.track_id())
        )


class TopicEvidenceView(LearningView):
    def get(self, request):
        tracks = active_tracks(request.user, self.track_id())
        readings, assessed = topic_evidence(tracks, timezone.now())
        return self.page(
            [
                {
                    "user_skill": track.pk,
                    "skill": track.skill.name,
                    "status": "observed"
                    if readings.get(track.pk)
                    else "insufficient"
                    if track.pk in assessed
                    else "no_history",
                    "topics": list(readings.get(track.pk, {}).values()),
                }
                for track in tracks
            ]
        )


class PlansView(LearningView):
    def get(self, request):
        preference = preferences(request.user)
        day = validate(DayInput(data=request.query_params)).get("date", local_day(preference))
        if abs((day - local_day(preference)).days) > 3650:
            raise ValidationError({"date": "Choose a date within ten years of today."})
        week = dates_for(day, True)
        return Response(
            {
                "today": local_day(preference),
                "dates": week,
                "days": preference.days,
                "results": plan_results(plans(request.user).filter(day__in=week)),
            }
        )


class PlanView(LearningView):
    def get(self, request, pk):
        return Response(plan_results([get_object_or_404(plans(request.user), pk=pk)])[0])


class GenerateView(LearningView):
    def post(self, request):
        data = validate(GenerateInput(data=request.data))
        if wait := consume_attempt("learning_generate", str(request.user.pk)):
            raise Throttled(wait=wait)
        day = data.pop("date", local_day(preferences(request.user)))
        ids = generate(request.user, day, **data)
        return Response({"results": plan_results(plans(request.user).filter(pk__in=ids))})


class ItemView(LearningView):
    def post(self, request, pk, action):
        form = {
            "complete": CompletionInput,
            "reschedule": RescheduleInput,
            "feedback": FeedbackInput,
        }.get(action, EmptyInput)
        data = validate(form(data=request.data))
        item = update_item(request.user, pk, action, data)
        return Response(item_data(item, bool(availability([item]))))


class FeedbackResetView(LearningView):
    @transaction.atomic
    def post(self, request):
        validate(EmptyInput(data=request.data))
        lock_account(request.user)
        Preference.objects.update_or_create(
            user=request.user, defaults={"feedback_reset_at": timezone.now()}
        )
        return Response(status=204)


class ProgressView(LearningView):
    def get(self, request):
        today = local_day(preferences(request.user))
        day = validate(DayInput(data=request.query_params)).get("date", today)
        if abs((day - today).days) > 3650:
            raise ValidationError({"date": "Choose a date within ten years of today."})
        first = dates_for(day, True)[0]
        return Response(progress(request.user, first, first + timedelta(days=6), today))


class ResourceView(LearningView):
    def get(self, request):
        class ResourceFilter(SkillInput):
            resource_type = serializers.ChoiceField(Format.choices, required=False)

        filters = validate(ResourceFilter(data=request.query_params))
        rows = (
            Resource.objects.filter(
                active=True,
                verification=Resource.Verification.VERIFIED,
                topic__skill__owner__isnull=True,
            )
            .select_related("topic__skill")
            .order_by("title", "pk")
        )
        if "skill" in filters:
            rows = rows.filter(topic__skill_id=filters["skill"])
        if "resource_type" in filters:
            rows = rows.filter(format=filters["resource_type"])
        return self.page(
            rows,
            lambda row: {
                "id": row.pk,
                "title": row.title,
                "description": row.description,
                "provider": row.provider,
                "url": row.url,
                "minutes": row.minutes,
                "format": row.format,
                "difficulty": row.difficulty,
                "topic": row.topic.name,
                "skill": row.topic.skill.name,
                "objective": row.objective,
                "language": row.language,
                "access": row.access,
                "reviewed_on": row.reviewed_on,
                "policy": POLICY,
            },
        )
