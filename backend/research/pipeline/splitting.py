from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from hashlib import sha256
from math import ceil, isfinite

from .contracts import (
    AT,
    BEFORE,
    FEATURES,
    PREDICTOR,
    PREDICTOR_NAMES,
    PipelineError,
    engineer,
    pipeline_window_valid,
)

PARTITIONS = ("train", "validation", "test")
PROTOCOLS = ("chronological", "user-disjoint", "combined")


@dataclass(frozen=True)
class SplitPolicy:
    protocol: str = "chronological"
    validation_fraction: float = 0.2
    test_fraction: float = 0.2
    seed: int = 2026
    purge_days: int = 0
    minimum_rows: int = 30
    minimum_participants: int = 9
    minimum_partition_rows: int = 3

    def __post_init__(self):
        if self.protocol not in PROTOCOLS:
            raise PipelineError("Unknown evaluation protocol.")
        if (
            not all(
                isfinite(value) and 0 < value < 0.5
                for value in (self.validation_fraction, self.test_fraction)
            )
            or self.validation_fraction + self.test_fraction >= 1
        ):
            raise PipelineError(
                "Validation and test fractions must leave an earlier training partition."
            )
        if (
            not all(
                type(value) is int
                for value in (
                    self.seed,
                    self.purge_days,
                    self.minimum_rows,
                    self.minimum_participants,
                    self.minimum_partition_rows,
                )
            )
            or not 0 <= self.seed <= 2**32 - 1
            or not 0 <= self.purge_days <= 365
        ):
            raise PipelineError("Invalid seed or purge days.")
        if (
            self.minimum_rows < 3
            or self.minimum_participants < 3
            or self.minimum_partition_rows < 1
        ):
            raise PipelineError(
                "Use at least three rows, three participants, and one row per partition."
            )


@dataclass
class SplitResult:
    partitions: dict
    discarded: dict
    issues: list[str]
    boundaries: tuple[datetime, ...] = ()

    def report(self):
        return {
            "counts": {name: len(self.partitions[name]) for name in PARTITIONS},
            "participant_counts": {
                name: len({row.participant for row in self.partitions[name]}) for name in PARTITIONS
            },
            "issues": self.issues,
            "discarded": self.discarded,
            "utc_boundaries": [value.isoformat() for value in self.boundaries],
        }


def holdout_groups(items, policy):
    count = len(items)
    validation = ceil(count * policy.validation_fraction)
    test = ceil(count * policy.test_fraction)
    train = count - validation - test
    if train < 1:
        return None
    return items[:train], items[train : train + validation], items[train + validation :]


def split(observations, policy):
    partitions = {name: [] for name in PARTITIONS}
    if (
        len(observations) < policy.minimum_rows
        or len({row.participant for row in observations}) < policy.minimum_participants
    ):
        return SplitResult(partitions, {}, ["insufficient_observations_or_participants"])

    temporal = policy.protocol != "user-disjoint"
    disjoint = policy.protocol != "chronological"
    group_map, boundaries = {}, ()
    if temporal:
        distinct_days = sorted({row.lineage.cutoff.date() for row in observations})
        groups = holdout_groups(distinct_days, policy)
        if groups is None:
            return SplitResult(partitions, {}, ["insufficient_distinct_cutoff_days"])
        boundaries = tuple(datetime.combine(group[0], time.min, tzinfo=UTC) for group in groups[1:])

    if disjoint:
        people = sorted(
            {row.participant for row in observations},
            key=lambda value: (sha256(f"{policy.seed}:{value}".encode()).hexdigest(), value),
        )
        groups = holdout_groups(people, policy)
        if groups is None:
            return SplitResult(
                partitions, {}, ["insufficient_disjoint_participant_groups"], boundaries
            )
        group_map = {
            person: name for name, group in zip(PARTITIONS, groups, strict=True) for person in group
        }

    discarded = Counter()
    gap = timedelta(days=policy.purge_days)
    for row in sorted(observations, key=lambda item: (item.lineage.cutoff, item.key)):
        group = group_map.get(row.participant)
        if temporal:
            window = row.lineage
            offset = sum(window.cutoff >= boundary for boundary in boundaries)
            if (offset and window.window_start < boundaries[offset - 1]) or (
                offset < len(boundaries) and window.label_at >= boundaries[offset] - gap
            ):
                discarded["crosses_temporal_boundary"] += 1
                continue
            name = PARTITIONS[offset]
            if group and name != group:
                discarded["combined_assignment_mismatch"] += 1
                continue
        else:
            name = group
        partitions[name].append(row)
    issues = [
        f"{name}_partition_too_small"
        for name, rows in partitions.items()
        if len(rows) < policy.minimum_partition_rows
    ]
    return SplitResult(partitions, dict(discarded), issues, boundaries)


def audit_features(names):
    if len(set(names)) != len(names) or set(names) != set(PREDICTOR_NAMES):
        return ["feature_columns_outside_allowlist"]
    if any(field.role != PREDICTOR or field.available not in (BEFORE, AT) for field in FEATURES):
        return ["unverified_feature_availability"]
    return []


def audit_split(result, policy, *, fitted_preprocessor=False):
    problems = set()
    pair_splits, attempt_splits, participant_splits = {}, {}, {}
    earlier = []
    gap = timedelta(days=policy.purge_days)
    for name in PARTITIONS:
        rows = result.partitions[name]
        for row in rows:
            window = row.lineage
            problems.update(audit_features(tuple(engineer(row))))
            if not pipeline_window_valid(window):
                problems.add("invalid_cutoff_or_label_order")
            if row.key in pair_splits:
                problems.add("duplicate_pair_assignment")
            pair_splits[row.key] = name
            for attempt in (window.baseline_attempt, window.followup_attempt):
                if attempt_splits.setdefault(attempt, name) != name:
                    problems.add("shared_attempt_across_splits")
            if (
                participant_splits.setdefault(row.participant, name) != name
                and policy.protocol != "chronological"
            ):
                problems.add("participant_crosses_split")
        if policy.protocol != "user-disjoint" and rows and earlier:
            if max(row.lineage.label_at for row in earlier) + gap >= min(
                row.lineage.window_start for row in rows
            ):
                problems.add("overlapping_temporal_windows_or_late_labels")
        earlier.extend(rows)
    if fitted_preprocessor:
        problems.add("preprocessing_fitted_during_preparation")
    return {
        "status": "failed" if problems else "passed" if pair_splits else "not_applicable",
        "issues": sorted(problems),
        "followup_fields_excluded": True,
        "participant_keys_excluded": True,
        "preprocessing_fitted": fitted_preprocessor,
        "question_overlap_role": "diagnostic",
    }
