"""Verify Phase 6.3's live no-data behavior without creating a model."""

import os
import sys
from io import StringIO
from json import loads
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")

import django

django.setup()

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection, transaction
from django.test import override_settings
from django.utils import timezone
from research.consent import record_consent
from research.exports import export_dataset, readiness
from research.models import ModelExperiment, ModelHoldoutUse
from research.pipeline.artifacts import evaluate, prepare
from research.pipeline.ingestion import load_dataset
from research.pipeline.splitting import SplitPolicy
from rest_framework.test import APIClient
from skills.models import Skill, UserSkill


def main():
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_database(), current_user")
        assert cursor.fetchone() == ("skillexpiry_db", "skillexpiry_user")
    active = readiness(timezone.now())
    earlier = ModelExperiment.objects.count(), ModelHoldoutUse.objects.count()
    users = get_user_model()
    email = f"phase63-smoke-{uuid4().hex}@example.invalid"
    with (
        TemporaryDirectory(prefix="stillskilled-phase63-") as temp,
        override_settings(BASE_DIR=Path(temp) / "backend"),
        transaction.atomic(),
    ):
        with connection.cursor() as cursor:
            cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        member = users.objects.create_user(email=email)
        track = UserSkill.objects.create(
            user=member, skill=Skill.objects.filter(source="system").first()
        )
        record_consent(member, True)
        now = timezone.now()
        assert (
            readiness(now)["consenting_participants"]
            == active["consenting_participants"]
        )
        if (
            active["eligible_pairs"] == 0
            and not ModelExperiment.objects.filter(status="approved").exists()
        ):
            assert readiness(now)["eligible_pairs"] == 0
            private = Path(temp) / ".research-exports"
            raw, prepared = private / "source", private / "prepared"
            export_dataset(raw, now)
            source = load_dataset(raw)
            policy = SplitPolicy()
            report, partitions = evaluate(source, policy)
            prepare(prepared, source, policy, "smoke", report, partitions)
            output = StringIO()
            try:
                call_command(
                    "train_ml_models",
                    prepared=str(prepared),
                    source_export=str(raw),
                    output=str(private / "must-not-exist"),
                    stdout=output,
                )
            except CommandError:
                assert loads(output.getvalue())["state"] == "no_data"
            else:
                raise AssertionError("Training ran for an empty dataset.")
            assert not (private / "must-not-exist").exists()
            client = APIClient(HTTP_HOST="localhost")
            client.force_authenticate(member)
            response = client.get(
                f"/api/v1/me/skills/{track.pk}/assessment-prediction/"
            )
            assert response.status_code == 200 and response.json()["prediction"] is None
        else:
            print(
                "Skipped empty-cohort artifact checks because live eligibility or approval changed."
            )
        transaction.set_rollback(True)
    assert not users.objects.filter(email=email).exists()
    assert (ModelExperiment.objects.count(), ModelHoldoutUse.objects.count()) == earlier
    print(
        "PostgreSQL experiment smoke passed. No models, holdout reservations or synthetic records were retained."
    )


if __name__ == "__main__":
    main()
