"""Controlled Phase 6.1 PostgreSQL check. All synthetic writes roll back."""

import os
import sys
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")

import django

django.setup()

from assessments.exposure import attempt_exposure
from assessments.models import (
    AssessmentItem,
    AssessmentVersion,
    QuestionOption,
    QuestionVersion,
)
from assessments.workflows import start, submit
from django.contrib.auth import get_user_model
from django.db import IntegrityError, connection, transaction
from django.utils import timezone
from research.consent import record_consent
from research.exports import readiness
from research.models import ResearchConsentEvent, ResearchPrivacyMarker
from rest_framework.test import APIClient
from skills.models import UserSkill


def rejects(operation):
    try:
        with transaction.atomic():
            operation()
            transaction.set_rollback(True)
    except IntegrityError:
        return
    raise AssertionError("PostgreSQL accepted a protected edit")


def main():
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_database(), current_user")
        assert cursor.fetchone() == ("skillexpiry_db", "skillexpiry_user")

    version = AssessmentVersion.objects.get(
        assessment__slug="phase61-python-beginner", status="published"
    )
    original_marker = ResearchPrivacyMarker.objects.get(pk=1).invalidated_at
    original_readiness = readiness(timezone.now())
    email = f"phase61-smoke-{uuid4().hex}@example.invalid"
    User = get_user_model()

    with transaction.atomic():
        member = User.objects.create_user(email=email)
        track = UserSkill.objects.create(user=member, skill=version.assessment.skill)
        granted = record_consent(member, True)
        first, _ = start(member, version, track.pk)
        submit(member, first.pk, [])
        second, _ = start(member, version, track.pk)

        assert attempt_exposure(second)["repeated_count"] == 2
        assert readiness(timezone.now()) == original_readiness
        client = APIClient(HTTP_HOST="localhost")
        client.force_authenticate(member)
        assert client.get("/api/v1/me/research-consent/").json()["participating"]
        assert (
            client.get(
                f"/api/v1/me/assessment-attempts/{second.pk}/exposure/"
            ).status_code
            == 200
        )

        item = version.items.first()
        rejects(
            lambda: QuestionVersion.objects.filter(pk=item.question_version_id).update(
                topic="changed"
            )
        )
        rejects(
            lambda: QuestionOption.objects.filter(
                question_version_id=item.question_version_id
            ).update(content="changed")
        )
        rejects(lambda: AssessmentItem.objects.filter(pk=item.pk).update(position=99))
        rejects(
            lambda: ResearchConsentEvent.objects.filter(pk=granted.pk).update(
                participating=False
            )
        )
        record_consent(member, False)
        assert not client.get("/api/v1/me/research-consent/").json()["participating"]
        assert ResearchPrivacyMarker.objects.get(pk=1).invalidated_at is not None
        transaction.set_rollback(True)
    assert not User.objects.filter(email=email).exists()
    assert ResearchPrivacyMarker.objects.get(pk=1).invalidated_at == original_marker
    assert readiness(timezone.now()) == original_readiness
    print(
        "PostgreSQL research smoke passed: immutable question data and consent, scoped exposure, synthetic exclusion and rollback."
    )


if __name__ == "__main__":
    main()
