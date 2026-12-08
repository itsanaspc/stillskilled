"""Run explicitly with the migrated, seeded local StillSkilled database."""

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

from assessments.models import AssessmentAttempt, AssessmentVersion
from assessments.workflows import start, submit
from django.contrib.auth import get_user_model
from django.db import IntegrityError, connection, connections, transaction
from django.utils import timezone
from rest_framework.test import APIClient
from retention.engine import refresh
from retention.models import RetentionConfiguration, SkillRetentionSnapshot
from retention.selectors import active_tracks
from skills.models import CompetencyEvidence, UserSkill


def expect_integrity_error(operation):
    try:
        with transaction.atomic():
            operation()
            transaction.set_rollback(True)
    except IntegrityError:
        return
    raise AssertionError("PostgreSQL accepted an invalid retention mutation")


def main():
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_database(), current_user")
        assert cursor.fetchone() == ("skillexpiry_db", "skillexpiry_user")

    users = get_user_model().objects
    prefix = f"phase5-smoke-{uuid4().hex}"
    emails = [f"{prefix}-{number}@example.invalid" for number in (1, 2)]
    version = AssessmentVersion.objects.get(
        assessment__slug="python-data-review", status="published"
    )

    try:
        with transaction.atomic():
            owner, outsider = (users.create_user(email=email) for email in emails)
            first = UserSkill.objects.create(user=owner, skill=version.assessment.skill)
            second = UserSkill.objects.create(
                user=outsider, skill=version.assessment.skill
            )
            attempt, _ = start(owner, version, first.pk)
            answers = [
                {"question_id": item["id"], "answer": item["rule"]["expected"]}
                for item in version.snapshot["questions"]
                if item["rule"]["mode"] == "single"
            ]
            result = submit(owner, attempt.pk, answers)
        baseline = result.evidence
        gate = Barrier(2)
        now = timezone.now()
        selection = active_tracks().filter(pk=first.pk)

        def worker():
            try:
                gate.wait(timeout=10)
                return refresh(selection, now=now)
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as workers:
            jobs = [workers.submit(worker) for _ in range(2)]
            outcomes = sorted(task.result(timeout=30) for task in jobs)
        assert outcomes == [(0, 1), (1, 0)], outcomes
        snapshot = SkillRetentionSnapshot.objects.get(
            user_skill=first, calculation_day=now.date()
        )
        assert snapshot.baseline_evidence_id == baseline.pk
        assert (
            snapshot.index == 100
            and snapshot.risk == "low"
            and snapshot.quality == "limited"
        )
        assert snapshot.inputs["baseline"]["score"] == 66.67

        fields = {
            "user_skill": first,
            "calculated_at": snapshot.calculated_at,
            "calculation_day": snapshot.calculation_day,
            "configuration": snapshot.configuration,
            "baseline_evidence": baseline,
            "index": snapshot.index,
            "risk": snapshot.risk,
            "quality": snapshot.quality,
            "parameters": snapshot.parameters,
            "inputs": snapshot.inputs,
        }
        expect_integrity_error(lambda: SkillRetentionSnapshot.objects.create(**fields))
        expect_integrity_error(
            lambda: SkillRetentionSnapshot.objects.create(
                **{**fields, "user_skill": second}
            )
        )
        expect_integrity_error(
            lambda: SkillRetentionSnapshot.objects.filter(pk=snapshot.pk).update(
                index=999
            )
        )
        expect_integrity_error(
            lambda: RetentionConfiguration.objects.filter(
                pk=snapshot.configuration_id
            ).update(half_life_days=1)
        )

        client = APIClient(HTTP_HOST="localhost")
        client.force_authenticate(owner)
        endpoint = f"/api/v1/me/skills/{first.pk}/retention/"
        assert client.get(endpoint).json()["baseline"]["evidence_id"] == baseline.pk
        client.force_authenticate(outsider)
        assert client.get(endpoint + "history/").status_code == 404

        baseline.delete()
        snapshot.refresh_from_db()
        assert snapshot.baseline_evidence_id is None and snapshot.index == 100
        client.force_authenticate(owner)
        assert client.get(endpoint).json()["index"] is None
        print(
            "PostgreSQL retention smoke passed: exactly one concurrent write, snapshot persistence, constraints, ownership, and deleted-evidence handling."
        )
    finally:
        with transaction.atomic():
            tracks = UserSkill.objects.filter(user__email__in=emails)
            SkillRetentionSnapshot.objects.filter(user_skill__in=tracks).delete()
            CompetencyEvidence.objects.filter(user_skill__in=tracks).delete()
            AssessmentAttempt.objects.filter(user__email__in=emails).delete()
            tracks.delete()
            users.filter(email__in=emails).delete()
        assert not users.filter(email__in=emails).exists()
        print("Synthetic retention smoke accounts and dependent records removed.")


if __name__ == "__main__":
    main()
