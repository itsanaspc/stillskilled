"""Exercise account-isolated concurrent planning on the migrated development database."""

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

from assessments.models import AssessmentVersion
from assessments.workflows import start, submit
from django.contrib.auth import get_user_model
from django.db import IntegrityError, connection, connections, transaction
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from learning.engine import preferences, recommend
from learning.models import Event, Item, Plan, Preference
from learning.planning import generate, update_item
from rest_framework.test import APIClient
from skills.models import Skill, UserSkill


def concurrently(operation):
    barrier = Barrier(2)

    def worker():
        try:
            barrier.wait(timeout=10)
            return operation()
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(worker) for _ in range(2)]
        return [job.result(timeout=30) for job in jobs]


def main():
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_database(), current_user")
        assert cursor.fetchone() == ("skillexpiry_db", "skillexpiry_user")
    users = get_user_model().objects
    run = uuid4().hex
    emails = [
        f"phase64-smoke-{run}-{label}@example.invalid" for label in ("owner", "other")
    ]
    try:
        owner, outsider = (users.create_user(email=email) for email in emails)
        now = timezone.now()
        track = UserSkill.objects.create(
            user=owner, skill=Skill.objects.get(name="Python")
        )
        Preference.objects.create(
            user=owner, days=list(range(7)), max_activities=1, daily_minutes=15
        )
        version = AssessmentVersion.objects.get(
            assessment__slug="python-data-review", status="published"
        )
        with transaction.atomic():
            attempt, _ = start(owner, version, track.pk)
            question = version.snapshot["questions"][0]
            submit(
                owner,
                attempt.pk,
                [
                    {
                        "question_id": question["id"],
                        "answer": question["rule"]["expected"],
                    }
                ],
            )
            with CaptureQueriesContext(connection) as queries:
                rows = recommend(owner, preferences(owner))
            assert rows and len(queries) <= 17
            print(
                f"Recommendation query count with one assessed skill: {len(queries)}."
            )
            transaction.set_rollback(True)
        plans = concurrently(lambda: generate(owner, now.date(), False, False, now))
        assert plans[0] == plans[1] and len(plans[0]) == 1
        plan = Plan.objects.get(user=owner)
        item = plan.items.get()
        assert item.minutes <= 15
        results = concurrently(
            lambda: update_item(owner, item.pk, "complete", {"actual_minutes": 9}).pk
        )
        assert results == [item.pk, item.pk]
        assert Event.objects.filter(item=item, action="complete").count() == 1
        item.refresh_from_db()
        assert item.state == Item.State.COMPLETED and item.actual_minutes == 9
        try:
            with transaction.atomic():
                Plan.objects.create(
                    user=owner,
                    day=plan.day,
                    budget=10,
                    max_activities=1,
                    timezone="UTC",
                    policy="learning-v1",
                )
        except IntegrityError:
            pass
        else:
            raise AssertionError("Duplicate owner/day plan was accepted")
        client = APIClient(HTTP_HOST="localhost")
        client.force_login(outsider)
        assert client.get(f"/api/v1/me/learning/plans/{plan.pk}/").status_code == 404
        assert (
            client.post(
                f"/api/v1/me/learning/items/{item.pk}/complete/", {}, format="json"
            ).status_code
            == 404
        )
        print(
            "PostgreSQL learning smoke passed: concurrency, persistence, uniqueness, account isolation, and bounded queries."
        )
    finally:
        users.filter(email__in=emails).delete()
        assert not users.filter(email__in=emails).exists()
        print("Synthetic learning accounts and dependent rows removed.")


if __name__ == "__main__":
    main()
