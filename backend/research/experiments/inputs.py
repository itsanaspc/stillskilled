from dataclasses import dataclass

from research.pipeline.artifacts import evaluate, open_prepared
from research.pipeline.contracts import (
    PREDICTION_CUTOFF,
    PREDICTOR_NAMES,
    PRIMARY_TARGET,
    PipelineError,
    engineer,
)
from research.pipeline.diagnostics import PRIVACY_MIN
from research.pipeline.ingestion import csv_values, read_csv
from research.pipeline.splitting import PARTITIONS, SplitPolicy


class TrainingBlocked(PipelineError):
    def __init__(self, state, reasons):
        self.state = state
        self.reasons = reasons
        super().__init__("Training is blocked.")


@dataclass(frozen=True)
class VerifiedTraining:
    manifest: dict
    source: object
    policy: SplitPolicy
    report: dict
    assignments: object


def verify_prepared_rows(files, assignments):
    expected = [(name, row) for name in PARTITIONS for row in assignments.partitions[name]]
    rows = read_csv(files["features.csv"], PREDICTOR_NAMES)
    labels = read_csv(files["labels.csv"], ("followup_score",))
    groups = read_csv(
        files["groups.csv"], ("row_index", "pair_id", "participant", "tracked_skill", "partition")
    )
    if not len(rows) == len(labels) == len(groups) == len(expected):
        raise PipelineError("Prepared row counts differ from the authorized partitions.")
    for index, ((name, record), features, labels_row, group) in enumerate(
        zip(expected, rows, labels, groups, strict=True), 1
    ):
        if (
            features != csv_values(engineer(record))
            or labels_row != csv_values({"followup_score": record.label["followup_score"]})
            or group
            != csv_values(
                {
                    "row_index": index,
                    "pair_id": record.key,
                    "participant": record.participant,
                    "tracked_skill": record.features["tracked_skill"],
                    "partition": name,
                }
            )
        ):
            raise PipelineError(
                "Prepared features, outcomes or assignments differ from the authorized data."
            )


def verify_training_inputs(prepared, source, protocol=None):
    manifest, dataset, files = open_prepared(prepared, source)
    policy = SplitPolicy(**manifest["split_configuration"])
    if protocol is not None and protocol != policy.protocol:
        raise PipelineError("Requested evaluation protocol differs from the signed prepared split.")
    if (
        manifest["prediction_target"] != PRIMARY_TARGET
        or manifest["prediction_cutoff"] != PREDICTION_CUTOFF
    ):
        raise PipelineError("Prepared target or cutoff is incompatible.")
    report, assignments = evaluate(dataset, policy)
    readiness = report["readiness"]
    if readiness["training_blocked"]:
        raise TrainingBlocked(readiness["state"], readiness["reasons"])
    conservative = SplitPolicy()
    if any(
        getattr(policy, name) < getattr(conservative, name)
        for name in ("minimum_rows", "minimum_participants", "minimum_partition_rows")
    ):
        raise TrainingBlocked("insufficient_data", ["prepared_policy_below_training_minimum"])
    if manifest["readiness"] != readiness["state"] or report["leakage_audit"]["status"] != "passed":
        raise TrainingBlocked("invalid_evaluation_splits", ["readiness_or_leakage_audit_failed"])
    if any(
        len({row.participant for row in assignments.partitions[name]}) < PRIVACY_MIN
        for name in PARTITIONS
    ):
        raise TrainingBlocked(
            "invalid_evaluation_splits", ["too_few_distinct_participants_per_partition"]
        )
    counts = {name: len(assignments.partitions[name]) for name in PARTITIONS}
    if manifest["row_counts"] != {
        "validated": len(dataset.observations),
        "prepared": sum(counts.values()),
        "partitions": counts,
    }:
        raise PipelineError("Signed prepared row counts do not match the rebuilt evaluation.")
    verify_prepared_rows(files, assignments)
    return VerifiedTraining(manifest, dataset, policy, report, assignments)
