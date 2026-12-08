import csv
import json
from dataclasses import asdict
from hmac import compare_digest
from pathlib import Path
from re import fullmatch
from tempfile import TemporaryDirectory

from django.utils import timezone
from django.utils.crypto import salted_hmac

from research.consent import POLICY_VERSION
from research.dataset import ELIGIBILITY_VERSION, SCHEMA_VERSION
from research.exports import digest, export_destination, withdrawals_since, write_json

from .contracts import (
    FEATURE_VERSION,
    FEATURES,
    NON_FEATURES,
    PREDICTION_CUTOFF,
    PREDICTOR_NAMES,
    PREPARED_VERSION,
    PREPROCESSING_VERSION,
    PRIMARY_TARGET,
    SPLIT_VERSION,
    PipelineError,
    engineer,
    targets,
)
from .diagnostics import readiness
from .ingestion import load_dataset, read_manifest, sha256, verified_files
from .splitting import PARTITIONS, audit_split, split

METADATA_FILES = ("feature_registry.json", "preprocessing.json", "report.json")
ROW_FILES = ("features.csv", "labels.csv", "groups.csv", "exploratory_targets.csv")


def evaluate(dataset, policy):
    candidates = dataset.observations if dataset.quality["status"] == "passed" else []
    assignments = split(candidates, policy)
    leakage = audit_split(assignments, policy)
    gate, diagnostics = readiness(dataset, assignments, leakage, policy)
    return {
        "source_export_id": "export-" + dataset.source_checksum[:24],
        "source_schema": SCHEMA_VERSION,
        "feature_schema": FEATURE_VERSION,
        "split_policy": SPLIT_VERSION,
        "validation": dataset.quality,
        "diagnostics": diagnostics,
        "splits": assignments.report(),
        "leakage_audit": leakage,
        "readiness": gate,
    }, assignments


def canonical(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    )


def signature(value):
    return salted_hmac(
        "stillskilled.research.prepared-manifest.v1", canonical(value), algorithm="sha256"
    ).hexdigest()


def write_csv(path, fields, rows):
    with path.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def write_rows(package, assignments):
    rows = [(name, row) for name in PARTITIONS for row in assignments.partitions[name]]
    write_csv(package / "features.csv", PREDICTOR_NAMES, (engineer(row) for _, row in rows))
    write_csv(
        package / "labels.csv",
        ("followup_score",),
        ({"followup_score": targets(row)["followup_score"]} for _, row in rows),
    )
    write_csv(
        package / "exploratory_targets.csv",
        ("observed_score_change",),
        ({"observed_score_change": targets(row)["observed_score_change"]} for _, row in rows),
    )
    write_csv(
        package / "groups.csv",
        ("row_index", "pair_id", "participant", "tracked_skill", "partition"),
        (
            {
                "row_index": index,
                "pair_id": row.key,
                "participant": row.participant,
                "tracked_skill": row.features["tracked_skill"],
                "partition": name,
            }
            for index, (name, row) in enumerate(rows, 1)
        ),
    )
    return len(rows)


def verify_source_is_current(dataset):
    if withdrawals_since(dataset.exported_at):
        raise PipelineError("Source snapshot is invalidated. Delete stale copies and regenerate.")
    source = export_destination(dataset.source_path)
    _, checksum = read_manifest(source)
    if checksum != dataset.source_checksum:
        raise PipelineError("Source manifest changed during preparation.")


def prepare(path, dataset, policy, dataset_version, report, assignments):
    if not fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,39}", dataset_version):
        raise PipelineError("Use a simple dataset version label of at most 40 characters.")
    if path.exists():
        raise PipelineError("The destination exists. Choose a new prepared directory.")
    if dataset.quality["status"] != "passed":
        raise PipelineError("Source data quality failed. Resolve reported issues before preparing.")
    verify_source_is_current(dataset)
    path.parent.mkdir(mode=0o700, exist_ok=True)
    with TemporaryDirectory(prefix="preparing-", dir=path.parent) as staging:
        package = Path(staging) / "dataset"
        package.mkdir(mode=0o700)
        write_json(
            package / "feature_registry.json",
            [asdict(field) for field in (*FEATURES, *NON_FEATURES)],
        )
        write_json(
            package / "preprocessing.json",
            {
                "version": PREPROCESSING_VERSION,
                "fitted": False,
                "numeric": "training-only median imputation and standard scaling",
                "flags": "preserve availability flags",
                "categorical": "one-hot encoding, unknown categories ignored",
            },
        )
        write_json(package / "report.json", report)
        written = 0 if report["readiness"]["training_blocked"] else write_rows(package, assignments)
        manifest = {
            "schema_version": PREPARED_VERSION,
            "dataset_version": dataset_version,
            "source_export_id": report["source_export_id"],
            "source_manifest_sha256": dataset.source_checksum,
            "source_generated_at": dataset.exported_at.isoformat(),
            "source_schema_version": SCHEMA_VERSION,
            "feature_schema_version": FEATURE_VERSION,
            "eligibility_policy_version": ELIGIBILITY_VERSION,
            "consent_policy_version": POLICY_VERSION,
            "preprocessing_configuration_version": PREPROCESSING_VERSION,
            "split_policy_version": SPLIT_VERSION,
            "split_configuration": asdict(policy),
            "prediction_target": PRIMARY_TARGET,
            "prediction_cutoff": PREDICTION_CUTOFF,
            "row_counts": {
                "validated": len(dataset.observations),
                "prepared": written,
                "partitions": {
                    name: len(assignments.partitions[name]) if written else 0 for name in PARTITIONS
                },
            },
            "exclusions": {
                "source": dataset.quality["exclusions"],
                "splitting": assignments.discarded,
            },
            "readiness": report["readiness"]["state"],
            "sha256": {file.name: digest(file) for file in package.iterdir()},
        }
        manifest["dataset_id"] = sha256(canonical(manifest).encode())
        manifest["generated_at"] = timezone.now().isoformat()
        manifest["signature"] = signature(manifest)
        write_json(package / "manifest.json", manifest)
        verify_source_is_current(dataset)
        if path.exists():
            raise PipelineError("The destination exists. Choose a new prepared directory.")
        package.rename(path)
    return manifest


def open_prepared(source, original_export):
    path = export_destination(source)
    manifest, _ = read_manifest(path)
    supplied = manifest.pop("signature", None)
    if not isinstance(supplied, str) or not compare_digest(supplied, signature(manifest)):
        raise PipelineError("Prepared manifest authentication failed.")
    if (
        manifest.get("schema_version") != PREPARED_VERSION
        or manifest.get("feature_schema_version") != FEATURE_VERSION
        or manifest.get("split_policy_version") != SPLIT_VERSION
        or manifest.get("preprocessing_configuration_version") != PREPROCESSING_VERSION
    ):
        raise PipelineError("Unsupported prepared package. Regenerate it.")
    original = load_dataset(original_export)
    if (
        original.quality["status"] != "passed"
        or original.source_checksum != manifest["source_manifest_sha256"]
    ):
        raise PipelineError("The source export has changed or is no longer eligible.")
    expected = METADATA_FILES + ROW_FILES if manifest["row_counts"]["prepared"] else METADATA_FILES
    files = verified_files(path, manifest, expected)
    verify_source_is_current(original)
    return manifest, original, files


def verify_prepared(source, original_export):
    manifest, _, _ = open_prepared(source, original_export)
    return {
        "status": "passed",
        "dataset_id": manifest["dataset_id"],
        "readiness": manifest["readiness"],
    }
