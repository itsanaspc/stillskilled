"""Run explicitly against the existing, migrated StillSkilled development database."""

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

from assessments.models import (
    AssessmentAttempt,
    AssessmentResult,
    AssessmentSchedule,
    AssessmentVersion,
)
from assessments.workflows import start, submit
from django.contrib.auth import get_user_model
from django.db import IntegrityError, connection, connections, transaction
from rest_framework.test import APIClient
from skills.models import CompetencyEvidence, UserSkill

User = get_user_model()
prefix = "phase4-smoke-" + uuid4().hex
emails = [f"{prefix}-{n}@example.invalid" for n in (1, 2)]
version = AssessmentVersion.objects.get(
    assessment__slug="python-data-review", status="published"
)

with connection.cursor() as cursor:
    cursor.execute("SELECT current_database(), current_user")
    assert cursor.fetchone() == ("skillexpiry_db", "skillexpiry_user")


def rejects_mutation(operation):
    try:
        with transaction.atomic():
            operation()
            transaction.set_rollback(True)
    except IntegrityError:
        return
    raise AssertionError("PostgreSQL accepted a protected mutation")


try:
    with transaction.atomic():
        owner, outsider = [User.objects.create_user(email=email) for email in emails]
        first = UserSkill.objects.create(user=owner, skill=version.assessment.skill)
        second = UserSkill.objects.create(user=outsider, skill=version.assessment.skill)
        attempt, _ = start(owner, version, first.pk)

    gate = Barrier(2)
    answers = [
        {
            "question_id": question["id"],
            "answer": question["rule"]["expected"][0]
            if question["rule"]["mode"] == "exact"
            else question["rule"]["expected"],
        }
        for question in version.snapshot["questions"]
    ]

    def grade():
        try:
            gate.wait(timeout=10)
            return submit(owner, attempt.pk, answers).pk
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as workers:
        left, right = (workers.submit(grade) for _ in range(2))
        assert left.result(timeout=20) == right.result(timeout=20)

    result = AssessmentResult.objects.get(attempt=attempt)
    evidence = CompetencyEvidence.objects.get(assessment_result=result)
    assert result.percentage == 100 and result.passed
    assert evidence.value == 100 and evidence.user_skill_id == first.pk
    assert AssessmentSchedule.objects.get(user_skill=first).interval_days == 30
    rejects_mutation(
        lambda: AssessmentVersion.objects.filter(pk=version.pk).update(snapshot={})
    )
    rejects_mutation(
        lambda: CompetencyEvidence.objects.filter(pk=evidence.pk).update(
            user_skill=second
        )
    )

    client = APIClient(HTTP_HOST="localhost")
    client.force_authenticate(owner)
    assert client.get("/api/v1/assessments/").status_code == 200
    route = f"/api/v1/me/assessment-attempts/{attempt.pk}/result/"
    assert client.get(route).status_code == 200
    client.force_authenticate(outsider)
    assert client.get(route).status_code == 404
    print(
        "Live PostgreSQL smoke passed: two concurrent submissions returned one result, one evidence row, and one schedule; protected mutations and cross-account access rejected."
    )
finally:
    with transaction.atomic():
        tracks = UserSkill.objects.filter(user__email__in=emails)
        CompetencyEvidence.objects.filter(user_skill__in=tracks).delete()
        AssessmentAttempt.objects.filter(user__email__in=emails).delete()
        tracks.delete()
        User.objects.filter(email__in=emails).delete()
    assert not User.objects.filter(email__in=emails).exists()
    print("Synthetic smoke accounts and dependent records removed.")
