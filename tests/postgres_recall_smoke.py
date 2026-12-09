"""Exercise Recalla on the local PostgreSQL database without provider I/O."""

import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")

import django

django.setup()

from core.models import AuthAttemptWindow
from core.records import Conflict
from django.contrib.auth import get_user_model
from django.db import IntegrityError, connection, connections, transaction
from django.http import Http404
from django.utils.crypto import salted_hmac
from recalla.configuration import Config
from recalla.conversations import claim_turn
from recalla.models import Conversation, ProviderLease, Turn
from recalla.usage import lease_provider
from rest_framework.exceptions import Throttled


def concurrent(operation):
    barrier = Barrier(2)

    def execute():
        try:
            barrier.wait(timeout=10)
            return operation()
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as executor:
        jobs = [executor.submit(execute) for _ in range(2)]
        return [job.result(timeout=30) for job in jobs]


def main():
    assert connection.vendor == "postgresql"
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_database(), current_user")
        assert cursor.fetchone() == ("skillexpiry_db", "skillexpiry_user")
    users = get_user_model().objects
    emails = [f"recalla-smoke-{uuid4().hex}@example.invalid" for _ in range(2)]
    owned_ids = []
    rate_keys = []
    # Only the unique synthetic account rate keys are touched outside rollback.
    stamp = datetime(2035, 1, 9, 10, 12, 23, tzinfo=UTC)
    try:
        owner, other = (users.create_user(email=email) for email in emails)
        for name, duration in (("minute", 60), ("day", 86400)):
            window_end = (int(stamp.timestamp()) // duration + 1) * duration
            rate_keys.append(
                salted_hmac(
                    "skillexpiry.auth-window",
                    f"recalla_{name}:{window_end}:{owner.pk}",
                    algorithm="sha256",
                ).hexdigest()
            )
        chat = Conversation.objects.create(user=owner)
        another = Conversation.objects.create(user=owner)
        owned_ids = [chat.pk, another.pk]
        config = Config(user_minute=1)
        payload = {
            "request_id": uuid4(),
            "text": "Synthetic request only.",
            "intent": "explain",
            "personal_context": False,
            "user_skill": None,
            "assessment": None,
        }
        with patch("core.rate_limit.timezone.now", return_value=stamp):
            first = concurrent(
                lambda: claim_turn(owner, chat.pk, config, payload=payload)
            )
            assert sum(claimed for _, claimed in first) == 1
            assert first[0][0].pk == first[1][0].pk
            turn = first[0][0]
            second = {**payload, "request_id": uuid4()}
            try:
                claim_turn(owner, another.pk, config, payload=second)
            except Conflict as exc:
                assert exc.detail["code"] == "reply_pending"
            else:
                raise AssertionError("Another conversation admitted a concurrent turn")
            try:
                claim_turn(other, chat.pk, config, payload=payload)
            except Http404:
                pass
            else:
                raise AssertionError("A separate account was admitted to the chat")
            try:
                with transaction.atomic():
                    Turn.objects.create(
                        conversation=chat,
                        request_id=payload["request_id"],
                        request={},
                        claim=uuid4(),
                        claimed_until=turn.claimed_until,
                    )
            except IntegrityError:
                pass
            else:
                raise AssertionError("Database accepted a duplicate pending turn")
            Turn.objects.filter(pk=turn.pk).update(
                status=Turn.Status.FAILED, claim=None, claimed_until=None
            )
            try:
                claim_turn(owner, another.pk, config, payload=second)
            except Throttled:
                assert AuthAttemptWindow.objects.filter(key__in=rate_keys).count() == 2
            else:
                raise AssertionError("The shared rate window allowed a second message")
        with transaction.atomic():
            future = datetime(2045, 8, 7, 12, tzinfo=UTC)
            cap = Config(global_day=1, concurrent=1)
            with patch("recalla.usage.timezone.now", return_value=future):
                lease, reason = lease_provider("gemini", cap, 3)
                assert lease and not reason
                assert lease_provider("groq", cap, 3) == (None, "busy")
                lease.delete()
                assert lease_provider("groq", cap, 3) == (None, "daily_limit")
            transaction.set_rollback(True)
        assert not ProviderLease.objects.filter(expires_at__year=2045).exists()
        print(
            "PostgreSQL Recalla smoke passed: ownership, concurrent idempotency, pending uniqueness, and shared quota enforcement."
        )
    finally:
        users.filter(email__in=emails).delete()
        AuthAttemptWindow.objects.filter(key__in=rate_keys).delete()
        assert not Conversation.objects.filter(pk__in=owned_ids).exists()
        assert not Turn.objects.filter(conversation_id__in=owned_ids).exists()
        print("Synthetic accounts, conversations and rate windows removed.")


if __name__ == "__main__":
    main()
