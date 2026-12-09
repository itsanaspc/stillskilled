from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.exceptions import APIException, Throttled, ValidationError
from rest_framework.response import Response

from core.api import PrivateResponseView
from core.records import StrictFieldsMixin, WorkspacePagination, lock_account

from .configuration import CLOUD, configuration
from .context import INTENTS, formal_assessment_active
from .conversations import (
    authorization,
    claim_turn,
    complete_turn,
    owned_conversations,
    require_enabled,
    reveal_exercise,
)
from .guidance import DISCLOSURE_VERSION
from .models import Conversation, Preference, Turn
from .usage import metric, paused

MAX_ID = 2**63 - 1


class PreferenceInput(StrictFieldsMixin, serializers.Serializer):
    cloud_providers = serializers.ListField(
        child=serializers.ChoiceField(CLOUD),
        max_length=len(CLOUD),
    )

    def validate_cloud_providers(self, value):
        return [provider for provider in CLOUD if provider in value]


class ChatInput(StrictFieldsMixin, serializers.Serializer):
    title = serializers.CharField(max_length=80, required=False)


class AssessmentInput(StrictFieldsMixin, serializers.Serializer):
    type = serializers.ChoiceField(("standard", "adaptive"))
    id = serializers.IntegerField(min_value=1, max_value=MAX_ID)


class MessageInput(StrictFieldsMixin, serializers.Serializer):
    request_id = serializers.UUIDField()
    text = serializers.CharField(max_length=4000)
    intent = serializers.ChoiceField(INTENTS, default="explain")
    personal_context = serializers.BooleanField(default=True)
    user_skill = serializers.IntegerField(
        min_value=1, max_value=MAX_ID, allow_null=True, default=None
    )
    assessment = AssessmentInput(allow_null=True, default=None)

    def validate_text(self, value):
        limit = self.context["config"].max_input
        if len(value) > limit:
            raise ValidationError(f"Write up to {limit} characters.")
        return value

    def validate(self, data):
        if data["assessment"] and data["intent"] != "assessment":
            raise ValidationError("Choose assessment explanation to use an assessment reference.")
        return data


class RetryInput(StrictFieldsMixin, serializers.Serializer):
    turn_id = serializers.UUIDField()


class RevealInput(StrictFieldsMixin, serializers.Serializer):
    attempted = serializers.BooleanField()

    def validate_attempted(self, value):
        if not value:
            raise ValidationError("Try the exercise first.")
        return value


def validated(serializer, request, **context):
    form = serializer(data=request.data, context=context)
    form.is_valid(raise_exception=True)
    return form.validated_data


def chat_data(chat):
    return {
        "id": chat.pk,
        "title": chat.title,
        "created_at": chat.created_at,
        "updated_at": chat.updated_at,
    }


def turn_data(turn):
    effective = turn.status
    if effective == Turn.Status.PENDING and turn.claimed_until <= timezone.now():
        effective = Turn.Status.FAILED
    reply = turn.reply
    if reply and not turn.revealed_at:
        reply = {key: value for key, value in reply.items() if key != "explanation"}
    return {
        "id": turn.pk,
        "request_id": turn.request_id,
        "status": effective,
        "reply": reply,
        "text": turn.request["text"],
        "intent": turn.request["intent"],
        "personal_context": turn.request["personal_context"],
        "user_skill": turn.request.get("user_skill"),
        "created_at": turn.created_at,
        "answered_at": turn.answered_at,
    }


class RecallaView(PrivateResponseView):
    def paginate(self, queryset, render):
        pager = WorkspacePagination()
        rows = pager.paginate_queryset(queryset, self.request, view=self)
        return pager.get_paginated_response([render(row) for row in rows])


class Status(RecallaView):
    def get(self, request):
        config = configuration()
        return Response(
            {
                "enabled": config.enabled,
                "assessment_active": formal_assessment_active(request.user),
                "configured_providers": [
                    {"name": item.name, "mode": item.mode, "cooldown": paused(item.name)}
                    for item in config.providers()
                ],
                "max_input_chars": config.max_input,
                "mode": config.mode
                if config.mode in ("cloud", "local", "hybrid", "rules")
                else "rules",
            }
        )


class Preferences(RecallaView):
    def get(self, request):
        return Response(
            {
                "cloud_providers": authorization(request.user),
                "disclosure_version": DISCLOSURE_VERSION,
            }
        )

    @transaction.atomic
    def patch(self, request):
        data = validated(PreferenceInput, request)
        lock_account(request.user)
        Preference.objects.update_or_create(
            user=request.user,
            defaults={
                "cloud_providers": data["cloud_providers"],
                "disclosure_version": DISCLOSURE_VERSION,
            },
        )
        return Response(
            {"cloud_providers": data["cloud_providers"], "disclosure_version": DISCLOSURE_VERSION}
        )


class Conversations(RecallaView):
    def get(self, request):
        return self.paginate(owned_conversations(request.user), chat_data)

    def post(self, request):
        require_enabled(configuration())
        data = validated(ChatInput, request)
        chat = Conversation.objects.create(user=request.user, **data)
        return Response(chat_data(chat), status=status.HTTP_201_CREATED)


class ConversationDetail(RecallaView):
    def get(self, request, conversation_id):
        chat = get_object_or_404(owned_conversations(request.user), pk=conversation_id)
        return Response(chat_data(chat))

    @transaction.atomic
    def patch(self, request, conversation_id):
        chat = get_object_or_404(
            owned_conversations(request.user).select_for_update(), pk=conversation_id
        )
        data = validated(ChatInput, request)
        if "title" in data:
            chat.title = data["title"]
            chat.save(update_fields=("title", "updated_at"))
        return Response(chat_data(chat))

    @transaction.atomic
    def delete(self, request, conversation_id):
        lock_account(request.user)
        chat = get_object_or_404(
            owned_conversations(request.user).select_for_update(), pk=conversation_id
        )
        chat.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


def send(request, conversation_id, config, **kwargs):
    try:
        turn, should_generate = claim_turn(request.user, conversation_id, config, **kwargs)
        if should_generate:
            turn = complete_turn(request.user, turn, config)
    except Throttled:
        metric("account", "rate_limited")
        raise
    except (APIException, Http404):
        raise
    except Exception:
        metric("application", "reply_error")
        return Response(
            {"detail": "Recalla could not finish this reply. Check the conversation or try again."},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
    data = turn_data(turn)
    return Response(data, status=202 if data["status"] == "pending" else 200)


class Messages(RecallaView):
    def get(self, request, conversation_id):
        chat = get_object_or_404(owned_conversations(request.user), pk=conversation_id)
        return self.paginate(chat.turns.all(), turn_data)

    def post(self, request, conversation_id):
        config = configuration()
        data = validated(MessageInput, request, config=config)
        return send(request, conversation_id, config, payload=data)


class Retry(RecallaView):
    def post(self, request, conversation_id):
        data = validated(RetryInput, request)
        return send(request, conversation_id, configuration(), retry_id=data["turn_id"])


class Reveal(RecallaView):
    def post(self, request, conversation_id, turn_id):
        validated(RevealInput, request)
        return Response(
            turn_data(
                reveal_exercise(
                    request.user,
                    conversation_id,
                    turn_id,
                    configuration(),
                )
            )
        )
