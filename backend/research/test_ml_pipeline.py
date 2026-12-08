import csv
import io
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import skipUnless
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase

from assessments.models import AssessmentVersion
from assessments.workflows import start, submit
from skills.models import UserSkill

from .consent import record_consent
from .dataset import LABEL_FIELDS
from .exports import digest, export_dataset
from .pipeline.artifacts import evaluate, prepare, verify_prepared
from .pipeline.contracts import PREDICTOR_NAMES, Lineage, Observation, PipelineError, engineer
from .pipeline.diagnostics import aggregate
from .pipeline.ingestion import ValidatedDataset, csv_values, load_dataset, validate_rows
from .pipeline.preprocessing import make_preprocessor, predictor_frame
from .pipeline.splitting import SplitPolicy, SplitResult, audit_features, audit_split, split

ORIGIN = datetime(2024, 6, 1, 12, tzinfo=UTC)


def key(number):
    return f"{number:064x}"


def fixture(index, person, cutoff, *, gap=3, practice=45, difficulty="beginner"):
    """Synthetic observations used only by the isolated pipeline unit tests."""
    end = ORIGIN + timedelta(days=cutoff)
    first = end - timedelta(days=gap)
    features = {
        "pair_id": key(index),
        "participant": key(person),
        "tracked_skill": key(1000 + person),
        "catalogue_skill": 1,
        "assessment_version": 1,
        "difficulty": difficulty,
        "grading_method": "deterministic",
        "grading_version": 1,
        "prediction_cutoff_utc_date": end.date().isoformat(),
        "baseline_score": 50.0,
        "baseline_answered": 2,
        "baseline_questions": 3,
        "elapsed_days": float(gap),
        "repeated_questions": 3,
        "followup_assigned_questions": 3,
        "practice_between_status": "unknown" if practice is None else "recorded",
        "practice_sessions_between": None if practice is None else 1,
        "practice_minutes_between": practice,
        "days_since_last_recorded_practice": None if practice is None else 1.0,
    }
    label = {
        "pair_id": key(index),
        "followup_score": 60.0 + index % 4,
        "followup_answered": 3,
        "label_available_utc_date": end.date().isoformat(),
    }
    return Observation(
        features,
        label,
        Lineage(
            index * 2,
            index * 2 + 1,
            first - timedelta(minutes=10),
            first,
            end,
            end + timedelta(minutes=10),
            "Synthetic scope",
        ),
    )


def policy(**options):
    return SplitPolicy(minimum_rows=3, minimum_participants=3, minimum_partition_rows=1, **options)


class PipelineUnitTests(SimpleTestCase):
    def test_feature_allowlist_and_unknown_practice(self):
        row = fixture(1, 1, 10, practice=None)
        predictors = engineer(row)
        self.assertEqual(tuple(predictors), PREDICTOR_NAMES)
        self.assertAlmostEqual(predictors["baseline_coverage"], 2 / 3)
        self.assertIsNone(predictors["practice_minutes_between"])
        self.assertEqual(predictors["practice_between_unknown"], 1)
        self.assertNotIn("followup_score", predictors)
        self.assertNotIn("participant", predictors)
        self.assertNotIn("pair_id", predictors)
        self.assertNotIn("repeated_questions", predictors)
        for field in ("participant", "followup_answered", "future_mean_score", "followup_score"):
            self.assertTrue(audit_features((*predictors, field)))

    def test_invalid_domain_rows_are_not_repaired(self):
        row = fixture(5, 1, 10)
        valid, label = csv_values(row.features), csv_values(row.label)
        cases = {
            "baseline_score": ("105", "invalid_score"),
            "prediction_cutoff_utc_date": ("2024-02-30", "invalid_date"),
            "elapsed_days": ("0", "ineligible_elapsed_time"),
            "repeated_questions": ("9", "invalid_same_form_overlap"),
            "participant": ("", "missing_or_invalid_grouping_key"),
            "catalogue_skill": ("0", "missing_or_invalid_identifier"),
            "baseline_answered": ("0", "invalid_answer_coverage"),
            "practice_minutes_between": ("-2", "invalid_integer"),
            "assessment_version": ("3", "record_differs_from_authoritative_data"),
            "grading_version": ("2", "record_differs_from_authoritative_data"),
        }
        for field, (value, reason) in cases.items():
            with self.subTest(field=field):
                accepted, rejected = validate_rows(
                    [{**valid, field: value}], [label], {row.key: row}, ORIGIN + timedelta(days=20)
                )
                self.assertEqual(accepted, [])
                self.assertEqual(rejected, {reason: 1})
        accepted, rejected = validate_rows(
            [valid, valid], [label], {row.key: row}, ORIGIN + timedelta(days=20)
        )
        self.assertFalse(accepted)
        self.assertEqual(rejected, {"duplicate_pair": 2})

    def test_chronological_split_purges_overlap_and_label_timing(self):
        rows = [fixture(index, index, index * 20 + 10) for index in range(1, 13)]
        evaluation = policy(protocol="chronological", purge_days=1)
        clean = split(rows, evaluation)
        self.assertEqual(audit_split(clean, evaluation)["status"], "passed")
        validation_start = clean.partitions["validation"][0]
        crossing = replace(
            validation_start,
            lineage=replace(
                validation_start.lineage, window_start=clean.boundaries[0] - timedelta(days=2)
            ),
        )
        noisy = [crossing if row.key == crossing.key else row for row in rows]
        purged = split(noisy, evaluation)
        self.assertEqual(
            purged.discarded["crosses_temporal_boundary"],
            clean.discarded.get("crosses_temporal_boundary", 0) + 1,
        )
        self.assertEqual(audit_split(purged, evaluation)["status"], "passed")
        self.assertLess(
            max(row.lineage.label_at for row in purged.partitions["train"]),
            min(row.lineage.window_start for row in purged.partitions["validation"]),
        )

    def test_user_disjoint_and_combined_are_deterministic(self):
        rows = [
            fixture(index * 100 + person, person, index * 100 + 10 + person)
            for index in range(3)
            for person in range(1, 16)
        ]
        for protocol in ("user-disjoint", "combined"):
            with self.subTest(protocol=protocol):
                evaluation = policy(protocol=protocol, seed=35)
                result = split(rows, evaluation)
                recovered = split(list(reversed(rows)), evaluation)
                self.assertEqual(result.report(), recovered.report())
                self.assertEqual(audit_split(result, evaluation)["status"], "passed")
                self.assertFalse(result.issues)

    def test_audit_detects_shared_attempt_duplicate_and_fitted_transformer(self):
        left = fixture(1, 1, 8)
        right = fixture(2, 2, 40)
        right = replace(
            right, lineage=replace(right.lineage, baseline_attempt=left.lineage.followup_attempt)
        )
        result = SplitResult({"train": [left], "validation": [right, left], "test": []}, {}, [])
        audited = audit_split(result, policy(), fitted_preprocessor=True)
        self.assertEqual(audited["status"], "failed")
        self.assertIn("shared_attempt_across_splits", audited["issues"])
        self.assertIn("duplicate_pair_assignment", audited["issues"])
        self.assertIn("overlapping_temporal_windows_or_late_labels", audited["issues"])
        self.assertIn("preprocessing_fitted_during_preparation", audited["issues"])

    def test_privacy_suppression_and_empty_gate(self):
        rows = [fixture(index, index, 10) for index in range(1, 6)]
        rows.append(fixture(7, 7, 50, difficulty="advanced", practice=None))
        diagnostics = aggregate(rows)
        self.assertEqual(
            diagnostics["distributions"]["difficulty"], {"status": "suppressed", "counts": {}}
        )
        self.assertIsNone(diagnostics["missing_rates"]["practice_minutes_between"]["rate"])
        data = ValidatedDataset(Path("unused"), "0" * 64, ORIGIN, [], {"status": "passed"})
        report, _ = evaluate(data, policy())
        self.assertEqual(report["readiness"]["state"], "no_data")
        self.assertTrue(report["readiness"]["training_blocked"])

    @skipUnless(
        all(find_spec(name) is not None for name in ("numpy", "pandas", "sklearn")),
        "optional research dependencies",
    )
    def test_preprocessor_is_unfitted_and_supports_training_only_fit(self):
        transformer = make_preprocessor()
        self.assertFalse(hasattr(transformer, "transformers_"))
        train = predictor_frame(
            [engineer(fixture(1, 1, 10, practice=10)), engineer(fixture(2, 2, 20, practice=30))]
        )
        held_out = predictor_frame(
            [engineer(fixture(3, 3, 50, practice=999, difficulty="advanced"))]
        )
        transformer.fit(train)
        imputer = transformer.named_transformers_["numeric"].named_steps["simpleimputer"]
        self.assertEqual(imputer.statistics_[4], 20)
        self.assertEqual(transformer.transform(held_out).shape[0], 1)
        self.assertFalse(hasattr(make_preprocessor(), "transformers_"))


class IngestionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_skill_catalogue", stdout=io.StringIO())
        with patch("django.utils.timezone.now", return_value=ORIGIN - timedelta(days=5)):
            call_command("seed_assessments", stdout=io.StringIO())
        cls.version = AssessmentVersion.objects.get(
            assessment__slug="python-data-review", status="published"
        )

    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.override = self.settings(BASE_DIR=Path(self.directory.name) / "backend")
        self.override.enable()
        self.addCleanup(self.override.disable)
        self.root = Path(self.directory.name) / ".research-exports"
        self.raw = self.root / "raw-source"

    def create_history(self, index, start_day, *, gap=3, correct=True):
        account = get_user_model().objects.create_user(f"phase62-synthetic-{index}@example.test")
        track = UserSkill.objects.create(user=account, skill=self.version.assessment.skill)
        with patch(
            "django.utils.timezone.now", return_value=ORIGIN + timedelta(days=start_day - 2)
        ):
            record_consent(account, True)
        for offset in (start_day, start_day + gap):
            stamp = ORIGIN + timedelta(days=offset)
            with patch("django.utils.timezone.now", return_value=stamp):
                attempt, _ = start(account, self.version, track.pk)
            answers = []
            for item in self.version.snapshot["questions"]:
                expected = item["rule"]["expected"]
                answer = expected[0] if item["rule"]["mode"] == "exact" else expected
                if not correct and offset != start_day and item["rule"]["mode"] == "exact":
                    answer = "synthetic incorrect response"
                answers.append({"question_id": item["id"], "answer": answer})
            with patch("django.utils.timezone.now", return_value=stamp + timedelta(minutes=1)):
                submit(account, attempt.pk, answers)
        with patch(
            "django.utils.timezone.now", return_value=ORIGIN + timedelta(days=start_day + 1)
        ):
            from practice.models import PracticeLog

            PracticeLog.objects.create(
                user_skill=track,
                practised_at=ORIGIN + timedelta(days=start_day + 1),
                duration_minutes=15,
                activity_type="review",
            )
        return account

    def manifest(self):
        return json.loads((self.raw / "manifest.json").read_text(encoding="utf-8"))

    def write_manifest(self, manifest):
        (self.raw / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    def test_manifest_checksums_unsupported_version_and_paths(self):
        export_dataset(self.raw, ORIGIN)
        self.assertEqual(load_dataset(self.raw).quality["status"], "passed")
        manifest = self.manifest()
        self.write_manifest({**manifest, "schema_version": "unsupported"})
        with self.assertRaisesRegex(ValueError, "schema"):
            load_dataset(self.raw)
        self.write_manifest(manifest)
        (self.raw / "features.csv").write_text("tampered", encoding="utf-8")
        with self.assertRaisesRegex(PipelineError, "checksum"):
            load_dataset(self.raw)
        with self.assertRaisesRegex(ValueError, "direct child"):
            load_dataset(self.root / ".." / ".research-exports" / "raw-source")

    def test_recomputed_checksums_do_not_authorize_modified_labels(self):
        self.create_history(1, 2)
        export_dataset(self.raw, ORIGIN + timedelta(days=20))
        label_path = self.raw / "labels.csv"
        with label_path.open(encoding="utf-8", newline="") as handle:
            [row] = list(csv.DictReader(handle))
        with label_path.open(mode="w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=LABEL_FIELDS)
            writer.writeheader()
            writer.writerow({**row, "followup_score": 19})
        manifest = self.manifest()
        manifest["sha256"]["labels.csv"] = digest(label_path)
        self.write_manifest(manifest)
        quality = load_dataset(self.raw).quality
        self.assertEqual(quality["status"], "failed")
        self.assertEqual(quality["exclusions"], {"record_differs_from_authoritative_data": 1})

    def test_prepared_package_reproducibility_roles_and_eligibility(self):
        for index in range(1, 7):
            self.create_history(
                index, index * 30, gap=8 if index % 2 else 3, correct=index % 2 == 0
            )
        export_dataset(self.raw, ORIGIN + timedelta(days=210))
        dataset = load_dataset(self.raw)
        evaluation = policy(protocol="chronological")
        report, assignments = evaluate(dataset, evaluation)
        self.assertEqual(report["readiness"]["state"], "ready_for_exploratory_experiments")
        first, second = self.root / "first-output", self.root / "second-output"
        one = prepare(first, dataset, evaluation, "pilot", report, assignments)
        two = prepare(second, dataset, evaluation, "pilot", report, assignments)
        self.assertEqual(one["dataset_id"], two["dataset_id"])
        self.assertEqual(one["sha256"], two["sha256"])
        with (first / "features.csv").open(encoding="utf-8", newline="") as handle:
            self.assertEqual(tuple(next(csv.reader(handle))), PREDICTOR_NAMES)
        self.assertIn(
            "participant", (first / "groups.csv").read_text(encoding="utf-8").splitlines()[0]
        )
        self.assertEqual(verify_prepared(first, self.raw)["status"], "passed")
        first_manifest = first / "manifest.json"
        original = first_manifest.read_text(encoding="utf-8")
        metadata = json.loads(original)
        first_manifest.write_text(
            json.dumps({**metadata, "dataset_version": "tampered"}), encoding="utf-8"
        )
        with self.assertRaisesRegex(PipelineError, "authentication"):
            verify_prepared(first, self.raw)
        first_manifest.write_text(original, encoding="utf-8")
        (first / "features.csv").write_text("untrusted", encoding="utf-8")
        with self.assertRaisesRegex(PipelineError, "checksum"):
            verify_prepared(first, self.raw)

    def test_withdrawal_invalidates_source_and_prepared_artifacts(self):
        account = self.create_history(1, 2)
        exported = ORIGIN + timedelta(days=20)
        export_dataset(self.raw, exported)
        dataset = load_dataset(self.raw)
        evaluation = policy()
        report, assignments = evaluate(dataset, evaluation)
        destination = self.root / "blocked-package"
        prepare(destination, dataset, evaluation, "pilot", report, assignments)
        self.assertFalse((destination / "features.csv").exists())
        with patch("django.utils.timezone.now", return_value=exported + timedelta(days=1)):
            record_consent(account, False)
        with self.assertRaisesRegex(ValueError, "stale"):
            load_dataset(self.raw)
        with self.assertRaisesRegex(ValueError, "stale"):
            verify_prepared(destination, self.raw)

    def test_empty_dry_run_does_not_write_and_gate_has_nonzero_option(self):
        export_dataset(self.raw, ORIGIN)
        output = io.StringIO()
        destination = self.root / "dry-run-target"
        call_command(
            "prepare_ml_dataset",
            source=str(self.raw),
            output=str(destination),
            dry_run=True,
            stdout=output,
        )
        report = json.loads(output.getvalue())
        self.assertEqual(report["readiness"]["state"], "no_data")
        self.assertFalse(destination.exists())
        with self.assertRaisesRegex(CommandError, "blocked"):
            call_command(
                "ml_training_readiness",
                source=str(self.raw),
                require_ready=True,
                stdout=io.StringIO(),
            )
