from dataclasses import asdict
from importlib.metadata import version
from itertools import batched, chain
from math import isclose
from pathlib import Path
from platform import python_version
from tempfile import TemporaryDirectory
from uuid import uuid4

from django.db import connection, transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac

from research.consent import POLICY_VERSION
from research.dataset import ELIGIBILITY_VERSION
from research.exports import digest, export_destination, write_json
from research.models import ModelExperiment, ModelHoldoutUse
from research.pipeline.artifacts import verify_source_is_current
from research.pipeline.contracts import (
    FEATURE_VERSION,
    PREPROCESSING_VERSION,
    PRIMARY_TARGET,
    PipelineError,
    engineer,
)
from research.pipeline.preprocessing import predictor_frame
from skills.models import Skill

from .estimators import confirm_on_test, select_on_validation
from .inputs import verify_training_inputs
from .numeric_artifact import ARTIFACT_FORMAT, freeze_model, predict_numeric
from .registry import LIVE_ORIGIN, MANIFEST_FORMAT, authorized_operator, privacy_lock, sign_manifest

LIMITATIONS = [
    "Predicts scores for the observed assessment versions; professional competence is outside scope.",
    "Same-form repetition may favor familiarity with questions.",
    "Opt-in, repeated completion and practice availability can create selection bias.",
    "Privacy suppression and sample size limit conclusions about subgroups.",
    "Approval permits controlled experimental use and does not establish scientific validity.",
]


def holdout_keys(rows):
    values = chain(
        (f"pair:{row.key}" for row in rows),
        (
            f"attempt:{identifier}"
            for row in rows
            for identifier in (row.lineage.baseline_attempt, row.lineage.followup_attempt)
        ),
    )
    return sorted(
        {
            salted_hmac("stillskilled.research.holdout.v1", value, algorithm="sha256").hexdigest()
            for value in values
        }
    )


def ensure_unused(protocol, keys):
    for group in batched(keys, 500):
        if ModelHoldoutUse.objects.filter(protocol=protocol, observation_digest__in=group).exists():
            raise PipelineError(
                "This protocol already used an overlapping holdout. Collect fresh eligible observations."
            )


def scope_key(row):
    return (
        row["catalogue_skill"],
        row["assessment_version"],
        row["grading_method"],
        row["grading_version"],
        row["difficulty"],
    )


def observed_scope(rows):
    bounds = {}
    for entry in rows:
        row = entry.features
        key = scope_key(row)
        elapsed, score = row["elapsed_days"], row["baseline_score"]
        group = bounds.setdefault(
            key, {"key": list(key), "elapsed": [elapsed, elapsed], "baseline": [score, score]}
        )
        for name, value in (("elapsed", elapsed), ("baseline", score)):
            group[name] = [min(group[name][0], value), max(group[name][1], value)]
    return list(bounds.values())


def numeric_parity(frozen, model, rows):
    features = [engineer(row) for row in rows[:12]]
    library = model.predict(predictor_frame(features))
    if not all(
        isclose(predict_numeric(frozen, features_row), expected, rel_tol=1e-7, abs_tol=1e-7)
        for features_row, expected in zip(features, library, strict=True)
    ):
        raise PipelineError("The numeric artifact did not reproduce estimator predictions.")


def run_training(prepared_path, source_export, output, config, operator, *, protocol=None):
    authorized_operator(operator)
    if connection.vendor != "postgresql":
        raise PipelineError(
            "Persistent training is available only against the authorized PostgreSQL research store."
        )
    data = verify_training_inputs(prepared_path, source_export, protocol)
    output = export_destination(output)
    if output.exists():
        raise PipelineError("Choose a new experiment directory.")
    protocol = data.policy.protocol
    partitions = data.assignments.partitions
    keys = holdout_keys(partitions["test"])
    ensure_unused(protocol, keys)
    verify_source_is_current(data.source)
    model, baselines, validation = select_on_validation(
        partitions["train"], partitions["validation"], config
    )
    confirmation = None
    frozen = None
    if validation["eligible_for_confirmation"]:
        frozen = freeze_model(model, validation["selected"]["algorithm"])
        numeric_parity(frozen, model, partitions["validation"])
    output.parent.mkdir(mode=0o700, exist_ok=True)
    moved = False
    try:
        with TemporaryDirectory(prefix="model-building-", dir=output.parent) as directory:
            package = Path(directory) / "experiment"
            package.mkdir(mode=0o700)
            with transaction.atomic():
                privacy_lock()
                verify_source_is_current(data.source)
                if output.exists():
                    raise PipelineError("Choose a new experiment directory.")
                identifier = uuid4()
                if frozen:
                    ensure_unused(protocol, keys)
                    skill_categories = dict(
                        Skill.objects.filter(
                            pk__in={row.features["catalogue_skill"] for row in partitions["test"]},
                        ).values_list("pk", "category__slug")
                    )
                    confirmation = confirm_on_test(
                        model, baselines, validation, partitions["test"], config, skill_categories
                    )
                confirmed = bool(confirmation and confirmation["passed_confirmation"])
                algorithm = validation["selected"]["algorithm"] if validation["selected"] else ""
                if confirmed:
                    write_json(package / "model.json", frozen)
                hashes = {file.name: digest(file) for file in package.iterdir()}
                manifest = {
                    "format": MANIFEST_FORMAT,
                    "origin": LIVE_ORIGIN,
                    "experiment_id": str(identifier),
                    "model_version": hashes.get("model.json", ""),
                    "artifact_format": ARTIFACT_FORMAT,
                    "algorithm": algorithm,
                    "source_directory": data.source.source_path.name,
                    "prepared_directory": export_destination(prepared_path).name,
                    "source_exported_at": data.source.exported_at.isoformat(),
                    "source_manifest_sha256": data.source.source_checksum,
                    "source_export_id": data.report["source_export_id"],
                    "prepared_dataset_id": data.manifest["dataset_id"],
                    "feature_schema": FEATURE_VERSION,
                    "consent_policy": POLICY_VERSION,
                    "eligibility_policy": ELIGIBILITY_VERSION,
                    "preprocessing_version": PREPROCESSING_VERSION,
                    "prediction_target": PRIMARY_TARGET,
                    "protocol": protocol,
                    "split_configuration": data.manifest["split_configuration"],
                    "trained_at": timezone.now().isoformat(),
                    "experiment_configuration": asdict(config),
                    "dependencies": {
                        "python": python_version(),
                        **{name: version(name) for name in ("numpy", "pandas", "scikit-learn")},
                    },
                    "validation": validation,
                    "test_confirmation": confirmation,
                    "leakage_audit": data.report["leakage_audit"]["status"],
                    "split_summary": data.report["splits"],
                    "scope": observed_scope(partitions["train"]) if confirmed else [],
                    "limitations": LIMITATIONS,
                    "sha256": hashes,
                }
                manifest["signature"] = sign_manifest(manifest)
                write_json(package / "manifest.json", manifest)
                record = ModelExperiment.objects.create(
                    id=identifier,
                    directory=output.name,
                    manifest_sha256=digest(package / "manifest.json"),
                    prepared_dataset_id=data.manifest["dataset_id"],
                    source_exported_at=data.source.exported_at,
                    protocol=protocol,
                    algorithm=algorithm,
                    model_version=manifest["model_version"],
                    operator=operator,
                    status=ModelExperiment.Status.EVALUATED
                    if confirmed
                    else ModelExperiment.Status.REJECTED,
                )
                if confirmation:
                    ModelHoldoutUse.objects.bulk_create(
                        [
                            ModelHoldoutUse(
                                experiment=record, protocol=protocol, observation_digest=key
                            )
                            for key in keys
                        ],
                        batch_size=500,
                    )
                package.rename(output)
                moved = True
            return record, manifest
    except Exception:
        if moved:
            (output / "model.json").unlink(missing_ok=True)
            (output / "manifest.json").unlink()
            output.rmdir()
        raise
