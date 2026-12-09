import logging
from datetime import timedelta
from time import monotonic
from uuid import uuid4

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from core.records import Conflict, lock_account

from .context import formal_assessment_active, resolve_scope, retrieve
from .guidance import DISCLOSURE_VERSION, SYSTEM, fallback, make_prompt
from .models import Conversation, Preference, Turn
from .providers import ProviderFailure, generate
from .usage import lease_provider, limit_turn, metric, record_failure

ACTIVE_MESSAGE = "Recalla pauses tutoring while a standard or adaptive assessment is active."


def require_enabled(config):
    if not config.enabled:
        raise PermissionDenied("Recalla is disabled for this workspace.")


def require_available(user, config):
    require_enabled(config)
    if formal_assessment_active(user):
        raise Conflict({"code": "assessment_active", "detail": ACTIVE_MESSAGE})


def authorization(user):
    pref = Preference.objects.filter(user=user, disclosure_version=DISCLOSURE_VERSION).first()
    return pref.cloud_providers if pref else []


def owned_conversations(user):
    return Conversation.objects.filter(user=user)


def clear_stale(user, now):
    Turn.objects.filter(
        conversation__user=user,
        status=Turn.Status.PENDING,
        claimed_until__lte=now,
    ).update(status=Turn.Status.FAILED, claim=None, claimed_until=None)


@transaction.atomic
def claim_turn(user, conversation_id, config, *, payload=None, retry_id=None):
    lock_account(user)
    require_available(user, config)
    chat = get_object_or_404(owned_conversations(user).select_for_update(), pk=conversation_id)
    now = timezone.now()
    clear_stale(user, now)
    if retry_id is not None:
        turn = get_object_or_404(chat.turns, pk=retry_id)
        if turn.status != Turn.Status.FAILED:
            return turn, False
    else:
        payload = payload.copy()
        request_id = payload.pop("request_id")
        turn = chat.turns.filter(request_id=request_id).first()
        if turn:
            if turn.request != payload:
                raise Conflict(
                    {
                        "code": "request_id_reused",
                        "detail": "This request ID belongs to a different message.",
                    }
                )
            return turn, False
    if Turn.objects.filter(conversation__user=user, status=Turn.Status.PENDING).exists():
        raise Conflict(
            {
                "code": "reply_pending",
                "detail": "Wait for your current Recalla reply before sending another message.",
            }
        )
    request = turn.request if turn else payload
    resolve_scope(user, request)
    limit_turn(user, config)

    claim, until = uuid4(), now + timedelta(seconds=config.timeout + 25)
    if turn:
        turn.status, turn.claim, turn.claimed_until = Turn.Status.PENDING, claim, until
        turn.save(update_fields=("status", "claim", "claimed_until"))
    else:
        turn = Turn.objects.create(
            conversation=chat,
            request_id=request_id,
            request=request,
            claim=claim,
            claimed_until=until,
        )
    if chat.title == "New conversation":
        title = " ".join(request["text"].split())[:64]
        chat.title = title
    chat.save(update_fields=("title", "updated_at"))
    return turn, True


def recent_history(turn, provider, config):
    if not turn.request["personal_context"] or not config.history_turns:
        return []
    return list(
        turn.conversation.turns.filter(
            status=Turn.Status.READY,
            created_at__lt=turn.created_at,
            request__personal_context=True,
            request__user_skill=turn.request.get("user_skill"),
            request__assessment=turn.request.get("assessment"),
            reply__provider=provider.name,
        ).only("request", "reply")[: config.history_turns]
    )


@transaction.atomic
def admit_provider(user, turn, config, provider):
    lock_account(user)
    require_available(user, config)
    if not Turn.objects.filter(
        pk=turn.pk,
        status=Turn.Status.PENDING,
        claim=turn.claim,
        claimed_until__gt=timezone.now(),
    ).exists():
        raise Conflict({"code": "request_expired", "detail": "This request is no longer active."})
    return provider.mode == "local" or provider.name in authorization(user)


def generate_reply(user, turn, config, context):
    deadline = monotonic() + config.timeout
    candidates = config.providers()
    reason = "rules_selected" if not candidates else "provider_not_authorized"
    approved = (
        authorization(user) if any(provider.mode == "cloud" for provider in candidates) else []
    )
    eligible = [
        provider for provider in candidates if provider.mode == "local" or provider.name in approved
    ]
    for index, provider in enumerate(eligible):
        if formal_assessment_active(user):
            raise Conflict({"code": "assessment_active", "detail": ACTIVE_MESSAGE})
        timeout = min(config.timeout, deadline - monotonic())
        if timeout < 1:
            reason = "timeout"
            break
        history = recent_history(turn, provider, config)
        prompt = make_prompt(turn.request, context, history, config)
        if index + 1 < len(eligible):
            timeout = min(timeout, max(1, config.timeout * 0.6))
        budget = min(timeout, deadline - monotonic())
        if budget < 1:
            reason = "timeout"
            break
        lease, gate_reason = lease_provider(provider.name, config, budget)
        if lease is None:
            reason = gate_reason
            if gate_reason in ("busy", "daily_limit"):
                metric("global", gate_reason)
            continue
        try:
            if not admit_provider(user, turn, config, provider):
                reason = "provider_not_authorized"
                continue
            remaining = min(budget, deadline - monotonic())
            if remaining < 1:
                reason = "timeout"
                break
            reply = generate(
                provider,
                SYSTEM,
                prompt,
                config.output_tokens,
                remaining,
                challenge=turn.request["intent"] == "challenge",
            )
            metric(provider.name, "success")
            return {**reply, "mode": provider.mode, "provider": provider.name}
        except ProviderFailure as exc:
            record_failure(provider.name, str(exc))
            logging.getLogger("stillskilled.security").warning(
                "recalla_provider_failure provider=%s", provider.name
            )
            reason = "provider_unavailable"
        finally:
            lease.delete()
    metric("rules", "delivered")
    return {**fallback(context), "mode": "rules", "provider": None, "fallback_reason": reason}


@transaction.atomic
def publish_reply(user, turn, config, reply):
    lock_account(user)
    require_available(user, config)
    now = timezone.now()
    updated = Turn.objects.filter(
        pk=turn.pk,
        claim=turn.claim,
        status=Turn.Status.PENDING,
        claimed_until__gt=now,
    ).update(
        status=Turn.Status.READY,
        reply=reply,
        answered_at=now,
        claim=None,
        claimed_until=None,
    )
    if not updated:
        raise Conflict({"code": "request_expired", "detail": "This request is no longer active."})
    turn.refresh_from_db()
    return turn


def complete_turn(user, turn, config):
    try:
        require_available(user, config)
        context = retrieve(user, turn.request)
        reply = generate_reply(user, turn, config, context)
        reply.update({"facts": context.facts, "references": context.references})
        return publish_reply(user, turn, config, reply)
    except Exception:
        # Conditional on the original claim so a delayed worker never overwrites a newer retry.
        Turn.objects.filter(pk=turn.pk, claim=turn.claim, status=Turn.Status.PENDING).update(
            status=Turn.Status.FAILED,
            claim=None,
            claimed_until=None,
        )
        raise


@transaction.atomic
def reveal_exercise(user, conversation_id, turn_id, config):
    lock_account(user)
    require_available(user, config)
    turn = get_object_or_404(
        Turn.objects.select_for_update().filter(
            conversation_id=conversation_id, conversation__user=user
        ),
        pk=turn_id,
        status=Turn.Status.READY,
    )
    if "exercise" not in turn.reply:
        raise Conflict("This reply does not contain an exercise.")
    if turn.revealed_at is None:
        turn.revealed_at = timezone.now()
        turn.save(update_fields=("revealed_at",))
    return turn
