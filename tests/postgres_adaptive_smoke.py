"""Exercise adaptive locks and constraints on the migrated local PostgreSQL database."""

import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")

import django

django.setup()

from assessments.adaptive_models import AdaptiveAssignment, AdaptiveAttempt
from assessments.adaptive_sessions import session, start
from django.contrib.auth import get_user_model
from django.db import IntegrityError, connection, connections, transaction
from django.http import Http404
from skills.models import Skill, UserSkill


def concurrently(operation):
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


def rejected(operation, label):
    try:
        with transaction.atomic():
            operation()
    except IntegrityError:
        print(f"Guard confirmed: {label}")
    else:
        raise AssertionError(f"Database accepted {label}")


def main():
    assert connection.vendor == "postgresql"
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_database(), current_user")
        assert cursor.fetchone() == ("skillexpiry_db", "skillexpiry_user")
    users = get_user_model().objects
    run = uuid4().hex
    emails = [
        f"phase65-smoke-{run}-{role}@example.invalid" for role in ("owner", "other")
    ]
    try:
        owner, other = (users.create_user(email=email) for email in emails)
        track = UserSkill.objects.create(
            user=owner, skill=Skill.objects.get(name="Python")
        )

        outcomes = concurrently(lambda: start(owner, track.pk, uuid4(), "intermediate"))
        assert sum(created for _, created in outcomes) == 1
        first = outcomes[0][0]
        run_id = first["id"]
        assert outcomes[1][0]["id"] == run_id
        attempt = AdaptiveAttempt.objects.get(pk=run_id)
        current = attempt.items.get()
        question = next(q for q in attempt.pool if q["identity"] == current.identity)
        expected = question["rule"]["expected"]
        answer = expected[0] if question["rule"]["mode"] == "exact" else expected

        rejected(
            lambda: AdaptiveAttempt.objects.filter(pk=run_id).update(pool=[]),
            "pool mutation",
        )
        rejected(
            lambda: AdaptiveAttempt.objects.create(
                user_skill=track,
                skill_name=attempt.skill_name,
                started_at=attempt.started_at,
                expires_at=attempt.expires_at,
                pool=attempt.pool,
                policy=attempt.policy,
                context={},
            ),
            "duplicate open attempt",
        )
        another = next(q for q in attempt.pool if q["identity"] != current.identity)
        rejected(
            lambda: AdaptiveAssignment.objects.create(
                attempt=attempt,
                identity=another["identity"],
                position=2,
                audit={},
            ),
            "second pending question",
        )

        responses = concurrently(
            lambda: session(owner, run_id, assignment=current.token, answer=answer)
        )
        assert responses[0]["question"] == responses[1]["question"]
        assert attempt.items.count() == 2
        assert attempt.items.filter(answered_at__isnull=False).count() == 1
        rejected(
            lambda: AdaptiveAssignment.objects.filter(pk=current.pk).update(
                awarded_marks=0,
            ),
            "finalized response change",
        )
        rejected(
            lambda: AdaptiveAssignment.objects.create(
                attempt=attempt,
                identity=current.identity,
                position=3,
                audit={},
            ),
            "repeated question assignment",
        )

        finals = concurrently(lambda: session(owner, run_id, end=True))
        assert finals[0]["result"] == finals[1]["result"]
        assert finals[0]["result"]["answered"] == 1
        assert finals[0]["status"] == "incomplete"
        rejected(
            lambda: AdaptiveAttempt.objects.filter(pk=run_id).update(result={}),
            "finalized result mutation",
        )
        try:
            session(other, run_id)
        except Http404:
            pass
        else:
            raise AssertionError("Another account was given the attempt")
        print("Concurrent start, answer and finalization and account isolation passed.")
    finally:
        users.filter(email__in=emails).delete()
        assert not users.filter(email__in=emails).exists()
        assert not AdaptiveAttempt.objects.filter(
            user_skill__user__email__in=emails
        ).exists()
        print("Synthetic accounts and dependent attempt records removed.")


if __name__ == "__main__":
    main()
