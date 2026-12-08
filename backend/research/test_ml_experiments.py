import json
from dataclasses import replace
from datetime import timedelta
from importlib.util import find_spec
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import skipUnless
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client, SimpleTestCase, TestCase
from rest_framework.test import APIClient

from assessments.models import AssessmentVersion
from assessments.workflows import start, submit
from practice.models import PracticeLog
from skills.models import UserSkill

from .consent import record_consent
from .experiments.estimators import (
    BASELINES,
    CANDIDATES,
    GRIDS,
    ExperimentConfig,
    baseline_functions,
    candidate,
    confirm_on_test,
    metrics,
    select_on_validation,
)
from .experiments.inputs import TrainingBlocked, verify_training_inputs
from .experiments.numeric_artifact import freeze_model, predict_numeric
from .experiments.prediction import eligible_features, within_scope
from .experiments.registry import (
    LIVE_ORIGIN,
    MANIFEST_FORMAT,
    approve,
    authorized_operator,
    change_status,
    invalidate_stale,
    promotable,
    sign_manifest,
    status_report,
    verify_record,
)
from .experiments.training import ensure_unused, holdout_keys, numeric_parity, observed_scope
from .exports import digest, export_dataset, write_json
from .models import ModelExperiment, ModelHoldoutUse, ResearchPrivacyMarker
from .pipeline.artifacts import evaluate, prepare
from .pipeline.contracts import (
    FEATURE_VERSION,
    PREPROCESSING_VERSION,
    PRIMARY_TARGET,
    PipelineError,
    engineer,
)
from .pipeline.ingestion import load_dataset
from .pipeline.preprocessing import predictor_frame
from .pipeline.splitting import SplitPolicy
from .test_ml_pipeline import ORIGIN, fixture


class EstimatorTests(SimpleTestCase):
    def test_last_mean_elapsed_and_metrics(self):
        rows = [
            fixture(1, 1, 20, gap=3),
            fixture(2, 2, 40, gap=10),
        ]
        baselines = baseline_functions(rows)
        self.assertEqual(baselines["last_observed"](rows[0]), rows[0].features["baseline_score"])
        self.assertEqual(baselines["training_mean"](rows[0]), 61.5)
        self.assertAlmostEqual(baselines["elapsed_linear"](rows[0]), 61)
        result = metrics([20, 40], [30, 40], ["a", "b"])
        self.assertEqual(result["mae"], 5)
        self.assertAlmostEqual(result["rmse"], 50**0.5)
        self.assertEqual(result["median_absolute_error"], 5)
        self.assertEqual(result["mean_bias"], 5)
        self.assertEqual(result["r_squared"], 0.5)
        self.assertIsNone(metrics([20, 20], [20, 25], ["a", "b"])["r_squared"])

    def test_holdout_reserves_shared_attempts_without_storing_their_ids(self):
        first = fixture(1, 1, 15)
        second = fixture(2, 1, 26)
        second = replace(
            second, lineage=replace(second.lineage, baseline_attempt=first.lineage.followup_attempt)
        )
        self.assertEqual(len(set(holdout_keys([first])) & set(holdout_keys([second]))), 1)
        self.assertTrue(all(len(key) == 64 for key in holdout_keys([first, second])))

    @skipUnless(find_spec("sklearn"), "optional research dependencies")
    def test_candidate_construction_and_json_parity(self):
        rows = [fixture(i, i, 20 + i * 3, gap=2 + i % 9, practice=10 + i * 2) for i in range(1, 25)]
        data = predictor_frame([engineer(row) for row in rows])
        outcome = [
            row.label["followup_score"] + row.features["practice_minutes_between"] / 3
            for row in rows
        ]
        for name in CANDIDATES:
            with self.subTest(name=name):
                fitted = candidate(name, GRIDS[name][0], 7).fit(data, outcome)
                artifact = freeze_model(fitted, name)
                numeric_parity(artifact, fitted, rows)
                self.assertIsInstance(predict_numeric(artifact, engineer(rows[1])), float)
                with self.assertRaisesMessage(PipelineError, "schema"):
                    predict_numeric(artifact, {**engineer(rows[1]), "followup_score": 90})

    @skipUnless(find_spec("sklearn"), "optional research dependencies")
    def test_validation_selection_and_test_never_refit(self):
        training = [fixture(i, i, 20 + i * 10, practice=10 + i) for i in range(1, 30)]
        validation = [
            fixture(i, i, 420 + i, practice=900, difficulty="advanced") for i in range(31, 41)
        ]
        held_out = [fixture(i, i, 900 + i, practice=10000) for i in range(41, 49)]
        config = ExperimentConfig(search_size=1)
        model, baselines, report = select_on_validation(training, validation, config)
        self.assertEqual(set(report["baselines"]), set(BASELINES))
        self.assertEqual(len(report["trials"]), 3)
        self.assertTrue(
            all(
                trial["validation"]["observations"] == len(validation) for trial in report["trials"]
            )
        )
        self.assertNotIn("test", report)
        imputer = (
            model.named_steps["preprocessing"]
            .named_transformers_["numeric"]
            .named_steps["simpleimputer"]
        )
        self.assertEqual(imputer.statistics_[4], 25.0)
        with patch.object(model, "fit", side_effect=AssertionError("test tried to fit")):
            confirmation = confirm_on_test(
                model, baselines, report, held_out, config, {1: "programming"}
            )
        self.assertEqual(confirmation["selected_model"]["observations"], len(held_out))
        self.assertEqual(set(confirmation["baselines"]), set(BASELINES))

    def test_numeric_inference_has_no_optional_dependency_import(self):
        features = engineer(fixture(1, 1, 15, practice=None))
        artifact = {
            "format": "numeric-regression-json-v1",
            "feature_order": list(features),
            "medians": [0] * 6,
            "centers": [0] * 6,
            "scales": [1] * 6,
            "categories": [["beginner"]],
            "calculation": {"kind": "linear", "bias": 55, "weights": [0] * 9},
        }
        import builtins

        importing = builtins.__import__

        def guard(name, *args, **kwargs):
            if name.split(".")[0] in ("numpy", "pandas", "sklearn", "joblib"):
                raise ModuleNotFoundError(name)
            return importing(name, *args, **kwargs)

        with patch("builtins.__import__", side_effect=guard):
            self.assertEqual(predict_numeric(artifact, features), 55)


class ExperimentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_skill_catalogue", stdout=StringIO())
        with patch("django.utils.timezone.now", return_value=ORIGIN - timedelta(days=5)):
            call_command("seed_assessments", stdout=StringIO())
        cls.owner = get_user_model().objects.create_user("experiment-owner@example.test")
        cls.other = get_user_model().objects.create_user("experiment-other@example.test")
        cls.operator = get_user_model().objects.create_superuser("experiment-operator@example.test")
        cls.version = AssessmentVersion.objects.get(
            assessment__slug="python-data-review", status="published"
        )
        cls.track = UserSkill.objects.create(user=cls.owner, skill=cls.version.assessment.skill)
        cls.foreign = UserSkill.objects.create(user=cls.other, skill=cls.version.assessment.skill)

    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.override = self.settings(BASE_DIR=Path(self.tmp.name) / "backend")
        self.override.enable()
        self.addCleanup(self.override.disable)
        self.private = Path(self.tmp.name) / ".research-exports"
        self.raw, self.prepared = self.private / "source", self.private / "prepared"

    def preparation(self, now):
        export_dataset(self.raw, now)
        data = load_dataset(self.raw)
        policy = SplitPolicy()
        report, assignments = evaluate(data, policy)
        prepare(self.prepared, data, policy, "empty-or-insufficient", report, assignments)

    def result_and_attempt(self):
        with patch("django.utils.timezone.now", return_value=ORIGIN - timedelta(days=1)):
            record_consent(self.owner, True)
        with patch("django.utils.timezone.now", return_value=ORIGIN):
            first, _ = start(self.owner, self.version, self.track.pk)
        answers = []
        for question in self.version.snapshot["questions"]:
            expected = question["rule"]["expected"]
            answers.append(
                {
                    "question_id": question["id"],
                    "answer": expected[0] if question["rule"]["mode"] == "exact" else expected,
                }
            )
        with patch("django.utils.timezone.now", return_value=ORIGIN + timedelta(minutes=2)):
            submit(self.owner, first.pk, answers)
        with patch("django.utils.timezone.now", return_value=ORIGIN + timedelta(days=10)):
            followup, _ = start(self.owner, self.version, self.track.pk)
        return first, followup, answers

    def test_empty_gate_no_fit_no_output_and_corrupt_manifest(self):
        self.preparation(ORIGIN)
        output = StringIO()
        target = self.private / "never-written"
        with patch("research.experiments.cli.authenticate_operator") as authenticate:
            call_command(
                "train_ml_models",
                prepared=str(self.prepared),
                source_export=str(self.raw),
                output=str(target),
                dry_run=True,
                stdout=output,
            )
        self.assertEqual(json.loads(output.getvalue())["state"], "no_data")
        authenticate.assert_not_called()
        self.assertFalse(target.exists())
        self.assertEqual(ModelExperiment.objects.count(), 0)
        manifest = self.prepared / "manifest.json"
        data = json.loads(manifest.read_text(encoding="utf-8"))
        data["readiness"] = "ready_for_exploratory_experiments"
        manifest.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesMessage(PipelineError, "authentication"):
            verify_training_inputs(self.prepared, self.raw)

    def test_insufficient_real_shape_and_withdrawn_source_stay_blocked(self):
        _, second, answers = self.result_and_attempt()
        with patch(
            "django.utils.timezone.now", return_value=ORIGIN + timedelta(days=10, minutes=2)
        ):
            submit(self.owner, second.pk, answers)
        self.preparation(ORIGIN + timedelta(days=11))
        with self.assertRaises(TrainingBlocked) as blocked:
            verify_training_inputs(self.prepared, self.raw)
        self.assertEqual(blocked.exception.state, "insufficient_data")
        with patch("django.utils.timezone.now", return_value=ORIGIN + timedelta(days=12)):
            record_consent(self.owner, False)
        with self.assertRaisesMessage(ValueError, "stale"):
            verify_training_inputs(self.prepared, self.raw)

    def registry_record(self):
        folder = self.private / "synthetic-registry-test"
        folder.mkdir(parents=True)
        row = ModelExperiment.objects.create(
            directory=folder.name,
            manifest_sha256="pending",
            prepared_dataset_id="a" * 64,
            source_exported_at=ORIGIN,
            protocol="chronological",
            algorithm="ridge",
            status=ModelExperiment.Status.EVALUATED,
        )
        write_json(
            folder / "model.json", {"format": "synthetic fixture, never an approved artifact"}
        )
        row.model_version = digest(folder / "model.json")
        data = {
            "format": MANIFEST_FORMAT,
            "experiment_id": str(row.pk),
            "prepared_dataset_id": row.prepared_dataset_id,
            "source_exported_at": ORIGIN.isoformat(),
            "model_version": row.model_version,
            "protocol": row.protocol,
            "algorithm": row.algorithm,
            "artifact_format": "numeric-regression-json-v1",
            "feature_schema": FEATURE_VERSION,
            "preprocessing_version": PREPROCESSING_VERSION,
            "eligibility_policy": "consecutive-same-form-v1",
            "consent_policy": "research-v1",
            "prediction_target": PRIMARY_TARGET,
            "origin": "synthetic_test",
            "leakage_audit": "passed",
            "limitations": ["test only"],
            "validation": {"eligible_for_confirmation": True},
            "test_confirmation": {"passed_confirmation": True},
            "sha256": {"model.json": row.model_version},
        }
        write_json(folder / "manifest.json", {**data, "signature": sign_manifest(data)})
        row.manifest_sha256 = digest(folder / "manifest.json")
        row.save(update_fields=("model_version", "manifest_sha256"))
        return row, folder

    def test_registry_signature_and_file_integrity_and_synthetic_approval_denial(self):
        row, folder = self.registry_record()
        manifest, _ = verify_record(row)
        self.assertFalse(promotable(row, manifest))
        self.assertTrue(promotable(row, {**manifest, "origin": LIVE_ORIGIN}))
        with self.assertRaisesMessage(PipelineError, "administrator"):
            approve(row.pk, self.owner, "An unauthorized approval attempt.")
        with self.assertRaisesMessage(PipelineError, "not eligible"):
            approve(row.pk, self.operator, "Reviewed limitations and scope.")
        (folder / "model.json").write_text("tampered", encoding="utf-8")
        with self.assertRaisesMessage(PipelineError, "checksum"):
            verify_record(row)
        (folder / "manifest.json").write_text("{}", encoding="utf-8")
        with self.assertRaisesMessage(PipelineError, "authentication"):
            verify_record(row)

    def test_holdout_reservation_and_withdrawal_revoke_registry(self):
        row, _ = self.registry_record()
        keys = holdout_keys([fixture(5, 1, 20)])
        ModelHoldoutUse.objects.create(
            experiment=row, protocol=row.protocol, observation_digest=keys[0]
        )
        with self.assertRaisesMessage(PipelineError, "overlapping holdout"):
            ensure_unused(row.protocol, keys)
        ensure_unused("user-disjoint", keys)
        with patch("django.utils.timezone.now", return_value=ORIGIN + timedelta(days=2)):
            record_consent(self.owner, True)
            record_consent(self.owner, False)
        self.assertIsNotNone(ResearchPrivacyMarker.objects.get(pk=1).invalidated_at)
        invalidate_stale()
        row.refresh_from_db()
        self.assertEqual(row.status, ModelExperiment.Status.INVALIDATED)
        result = change_status(row.pk, self.operator, retire=True)
        self.assertEqual(result.status, ModelExperiment.Status.INVALIDATED)

    def test_prediction_eligibility_and_scope_at_server_cutoff(self):
        _, attempt, _ = self.result_and_attempt()
        row = eligible_features(self.track, attempt, ORIGIN + timedelta(days=10, minutes=1))
        self.assertAlmostEqual(row["elapsed_days"], 10 - 2 / (24 * 60), places=3)
        self.assertEqual(row["baseline_score"], 100)
        self.assertTrue(
            within_scope(row, observed_scope([replace(fixture(1, 1, 30), features=row)]))
        )
        self.assertFalse(
            within_scope(
                {**row, "elapsed_days": 90},
                observed_scope([replace(fixture(1, 1, 30), features=row)]),
            )
        )
        with self.assertRaisesMessage(PipelineError, "eligible_open_attempt"):
            eligible_features(self.track, attempt, attempt.expires_at)

    def test_owner_only_prediction_and_unavailable_retention_fallback(self):
        _, attempt, _ = self.result_and_attempt()
        client = APIClient()
        route = f"/api/v1/me/skills/{self.track.pk}/assessment-prediction/"
        self.assertEqual(client.get(route).status_code, 403)
        client.force_authenticate(self.other)
        self.assertEqual(client.get(route).status_code, 404)
        own_but_wrong_attempt = (
            f"/api/v1/me/skills/{self.foreign.pk}/assessment-prediction/?attempt={attempt.pk}"
        )
        self.assertEqual(client.get(own_but_wrong_attempt).status_code, 404)
        client.force_authenticate(self.owner)
        result = client.get(route, {"attempt": attempt.pk})
        self.assertEqual(result.json()["reason"], "no_approved_model")
        self.assertIsNone(result.json()["prediction"])
        detail = client.get(f"/api/v1/me/skills/{self.track.pk}/retention/").json()
        self.assertIsNotNone(detail["index"])
        self.assertEqual(detail["baseline"]["score"], 100)
        self.assertEqual(status_report()["approved_models"], 0)

    def test_admin_visibility_and_operator_restriction(self):
        request = Client()
        path = "/admin/research/modelexperiment/status/"
        request.force_login(self.owner)
        self.assertEqual(request.get(path).status_code, 302)
        with self.assertRaisesMessage(PipelineError, "administrator"):
            authorized_operator(self.owner)
        request.force_login(self.operator)
        response = request.get(path)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["prediction_availability"], "unavailable")

    def test_ready_synthetic_package_rechecks_rows_without_training(self):
        for index in range(36):
            person = get_user_model().objects.create_user(
                f"experiment-fixture-{index}@example.test"
            )
            track = UserSkill.objects.create(user=person, skill=self.version.assessment.skill)
            initial = ORIGIN + timedelta(days=index * 20)
            with patch("django.utils.timezone.now", return_value=initial - timedelta(days=1)):
                record_consent(person, True)
            with patch("django.utils.timezone.now", return_value=initial + timedelta(days=1)):
                PracticeLog.objects.create(
                    user_skill=track,
                    practised_at=initial + timedelta(days=1),
                    duration_minutes=20,
                    activity_type="exercise",
                )
            gap = 3 if index % 2 else 8
            for offset in (0, gap):
                opened = initial + timedelta(days=offset)
                with patch("django.utils.timezone.now", return_value=opened):
                    attempt, _ = start(person, self.version, track.pk)
                answers = []
                for question in self.version.snapshot["questions"]:
                    answer = question["rule"]["expected"]
                    if question["rule"]["mode"] == "exact":
                        answer = "incorrect fixture response" if offset and index % 2 else answer[0]
                    answers.append({"question_id": question["id"], "answer": answer})
                with patch("django.utils.timezone.now", return_value=opened + timedelta(minutes=2)):
                    submit(person, attempt.pk, answers)
        self.preparation(ORIGIN + timedelta(days=735))
        data = verify_training_inputs(self.prepared, self.raw, "chronological")
        self.assertEqual(data.report["readiness"]["state"], "ready_for_exploratory_experiments")
        self.assertTrue(all(len(rows) >= 5 for rows in data.assignments.partitions.values()))

        with patch("research.experiments.cli.run_training") as train:
            result = StringIO()
            call_command(
                "train_ml_models",
                prepared=str(self.prepared),
                source_export=str(self.raw),
                dry_run=True,
                stdout=result,
            )
        self.assertEqual(json.loads(result.getvalue())["state"], "ready")
        train.assert_not_called()
        self.assertFalse(ModelExperiment.objects.exists())
