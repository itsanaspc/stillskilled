"""Live Phase 6.2 check. Synthetic consent events roll back and no real rows are exported."""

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
from django.db import connection, transaction
from django.test import override_settings
from django.utils import timezone
from research.consent import record_consent
from research.dataset import consenting_events
from research.exports import export_dataset, readiness
from research.models import ResearchPrivacyMarker
from research.pipeline.artifacts import evaluate, prepare, verify_prepared
from research.pipeline.ingestion import load_dataset
from research.pipeline.splitting import SplitPolicy


def main():
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_database(), current_user")
        assert cursor.fetchone() == ("skillexpiry_db", "skillexpiry_user")

    current = readiness(timezone.now())
    marker = ResearchPrivacyMarker.objects.get(pk=1).invalidated_at
    before = consenting_events(timezone.now()).count()
    email = f"phase62-smoke-{uuid4().hex}@example.invalid"
    users = get_user_model().objects

    with (
        TemporaryDirectory(prefix="stillskilled-phase62-") as root,
        override_settings(BASE_DIR=Path(root) / "backend"),
        transaction.atomic(),
    ):
        with connection.cursor() as cursor:
            cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        account = users.create_user(email=email)
        record_consent(account, True)
        assert consenting_events(timezone.now()).count() == before
        if current["eligible_pairs"] == 0:
            private = Path(root) / ".research-exports"
            raw, target = private / "empty-export", private / "prepared-empty"
            generated = timezone.now()
            assert readiness(generated)["eligible_pairs"] == 0
            export_dataset(raw, generated)
            source = load_dataset(raw)
            assert source.quality["status"] == "passed" and not source.observations
            policy = SplitPolicy()
            report, assignments = evaluate(source, policy)
            prepare(target, source, policy, "smoke", report, assignments)
            assert report["readiness"]["state"] == "no_data"
            assert not (target / "features.csv").exists()
            assert verify_prepared(target, raw)["status"] == "passed"
            for cmd, extra in (
                ("validate_ml_dataset", {"source": str(source.source_path)}),
                ("ml_dataset_diagnostics", {"source": str(source.source_path)}),
                ("ml_training_readiness", {"source": str(source.source_path)}),
                (
                    "prepare_ml_dataset",
                    {"source": str(source.source_path), "dry_run": True},
                ),
                (
                    "validate_ml_dataset",
                    {"source": str(target), "source_export": str(raw)},
                ),
            ):
                output = StringIO()
                call_command(cmd, stdout=output, **extra)
                result = loads(output.getvalue())
                assert result.get("status", "passed") == "passed"
                if "readiness" in result and isinstance(result["readiness"], dict):
                    assert result["readiness"]["state"] == "no_data"
            record_consent(account, False)
            try:
                verify_prepared(target, raw)
            except ValueError as error:
                assert "stale" in str(error)
            else:
                raise AssertionError("A withdrawn source remained usable.")
        else:
            record_consent(account, False)
            print("Live data is present. The smoke check skipped creating any export.")
        transaction.set_rollback(True)

    assert not users.filter(email=email).exists()
    assert ResearchPrivacyMarker.objects.get(pk=1).invalidated_at == marker
    print(
        "PostgreSQL ML pipeline smoke passed. Synthetic rows rolled back; temporary packages removed."
    )
    print(
        f"Live eligible rows: {current['eligible_pairs']}. Live consenting participants: {current['consenting_participants']}."
    )


if __name__ == "__main__":
    main()
