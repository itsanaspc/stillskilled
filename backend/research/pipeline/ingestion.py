import csv
import hashlib
import io
import json
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from re import fullmatch

from research.dataset import FEATURE_FIELDS, LABEL_FIELDS, Readiness, build_dataset_with_lineage
from research.exports import export_destination, require_current_export

from .contracts import (
    MAX_FILE_BYTES,
    MAX_ROWS,
    Lineage,
    Observation,
    PipelineError,
    day,
    integer,
    number,
    pipeline_window_valid,
)

SOURCE_FILES = ("features.csv", "labels.csv", "dictionary.json")


def checked_bytes(path, limit=MAX_FILE_BYTES):
    if path.resolve() != path or not path.is_file():
        raise PipelineError("Unexpected or linked package file.")
    try:
        with path.open("rb") as source:
            content = source.read(limit + 1)
    except OSError as error:
        raise PipelineError("A required package file could not be read.") from error
    if len(content) > limit:
        raise PipelineError("A package file exceeds the supported size limit.")
    return content


def sha256(content):
    return hashlib.sha256(content).hexdigest()


def no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise PipelineError("Duplicate JSON keys in package metadata.")
        result[key] = value
    return result


def parse_json(content):
    try:
        value = json.loads(content, object_pairs_hook=no_duplicate_keys)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as error:
        raise PipelineError("Invalid package JSON.") from error
    if not isinstance(value, dict):
        raise PipelineError("Package metadata must be a JSON object.")
    return value


def read_manifest(path):
    raw = checked_bytes(path / "manifest.json", 1024 * 1024)
    return parse_json(raw), sha256(raw)


def verified_files(path, manifest, expected):
    hashes = manifest.get("sha256")
    if not isinstance(hashes, dict) or set(hashes) != set(expected):
        raise PipelineError("Package checksum entries do not match its required files.")
    contents = {}
    for name in expected:
        content = checked_bytes(path / name)
        if hashes[name] != sha256(content):
            raise PipelineError("Package checksum verification failed.")
        contents[name] = content
    return contents


def read_csv(content, fields):
    try:
        reader = csv.DictReader(io.StringIO(content.decode("utf-8"), newline=""), strict=True)
        if reader.fieldnames != list(fields):
            raise PipelineError("Dataset columns do not match the versioned schema.")
        rows = []
        for row in reader:
            if len(rows) >= MAX_ROWS:
                raise PipelineError("Dataset exceeds the supported row limit.")
            if None in row or None in row.values():
                raise PipelineError("Dataset has a truncated or extra CSV field.")
            rows.append(row)
        return rows
    except (UnicodeError, csv.Error) as error:
        raise PipelineError("Invalid dataset CSV.") from error


def valid_key(value):
    return isinstance(value, str) and fullmatch(r"[0-9a-f]{64}", value) is not None


def validate_fields(features, label, generated):
    for field in ("pair_id", "participant", "tracked_skill"):
        if not valid_key(features[field]):
            raise PipelineError("missing_or_invalid_grouping_key")
    for field in ("catalogue_skill", "assessment_version", "grading_version"):
        if features[field] == "" or not integer(features[field]):
            raise PipelineError("missing_or_invalid_identifier")
    if (
        features["difficulty"] not in {"beginner", "intermediate", "advanced"}
        or features["grading_method"] != "deterministic"
    ):
        raise PipelineError("invalid_difficulty_or_grader")
    if not features["prediction_cutoff_utc_date"]:
        raise PipelineError("missing_prediction_cutoff")
    cutoff, outcome = (
        day(features["prediction_cutoff_utc_date"]),
        day(label["label_available_utc_date"]),
    )
    if not cutoff <= outcome <= generated.date():
        raise PipelineError("invalid_outcome_timing")
    try:
        number(features["baseline_score"], high=100)
        number(label["followup_score"], high=100)
    except PipelineError as error:
        raise PipelineError("invalid_score") from error
    if number(features["elapsed_days"]) < 1:
        raise PipelineError("ineligible_elapsed_time")
    baseline_count, followup_count = (
        integer(features[field]) for field in ("baseline_questions", "followup_assigned_questions")
    )
    baseline_answers = integer(features["baseline_answered"])
    followup_answers = integer(label["followup_answered"])
    if not (
        1 <= baseline_count == followup_count <= 40
        and baseline_count <= baseline_answers * 2 <= baseline_count * 2
        and followup_count <= followup_answers * 2 <= followup_count * 2
    ):
        raise PipelineError("invalid_answer_coverage")
    if integer(features["repeated_questions"]) != followup_count:
        raise PipelineError("invalid_same_form_overlap")
    count, minutes = features["practice_sessions_between"], features["practice_minutes_between"]
    last = features["days_since_last_recorded_practice"]
    if features["practice_between_status"] == "unknown":
        if count != "" or minutes != "":
            raise PipelineError("inconsistent_unknown_practice")
    elif features["practice_between_status"] == "recorded":
        sessions, duration = integer(count), integer(minutes)
        if not 0 < sessions <= duration <= 480 * sessions or last == "":
            raise PipelineError("invalid_practice_duration")
    else:
        raise PipelineError("invalid_practice_status")
    if last != "":
        number(last)


def csv_values(record):
    return {key: "" if value is None else str(value) for key, value in record.items()}


def validate_rows(features, labels, authorized, generated):
    counts = Counter(row["pair_id"] for row in features)
    label_counts = Counter(row["pair_id"] for row in labels)
    label_map = {row["pair_id"]: row for row in labels}
    accepted, rejected = [], Counter()
    for row in features:
        key = row["pair_id"]
        try:
            if counts[key] != 1 or label_counts[key] > 1:
                raise PipelineError("duplicate_pair")
            if key not in label_map:
                raise PipelineError("missing_followup_label")
            outcome = label_map[key]
            validate_fields(row, outcome, generated)
            if key not in authorized:
                raise PipelineError("pair_not_authorized")
            expected = authorized[key]
            if row != csv_values(expected.features) or outcome != csv_values(expected.label):
                raise PipelineError("record_differs_from_authoritative_data")
            if not pipeline_window_valid(expected.lineage):
                raise PipelineError("ineligible_observation_window")
            accepted.append(expected)
        except PipelineError as error:
            rejected[str(error)] += 1
    orphan_labels = sum(count for key, count in label_counts.items() if key not in counts)
    if orphan_labels:
        rejected["orphan_followup_label"] = orphan_labels
    return accepted, dict(sorted(rejected.items()))


@dataclass(frozen=True)
class ValidatedDataset:
    source_path: Path
    source_checksum: str
    exported_at: datetime
    observations: list[Observation]
    quality: dict


def load_dataset(source):
    path = export_destination(source)
    manifest, checksum = read_manifest(path)
    try:
        generated = require_current_export(manifest).astimezone(UTC)
        filters = manifest["filters"]
        if not isinstance(filters, dict) or set(filters) != {"catalogue_skill"}:
            raise PipelineError("Unsupported research export filters.")
        skill = filters["catalogue_skill"]
        if skill is not None and (type(skill) is not int or not 1 <= skill < 2**63):
            raise PipelineError("Invalid catalogue filter.")
        reported = manifest["summary"]["eligible_pairs"]
        if type(reported) is not int or not 0 <= reported <= MAX_ROWS:
            raise PipelineError("Invalid eligible pair count in the source manifest.")
    except (KeyError, TypeError, OverflowError) as error:
        raise PipelineError("Invalid source manifest metadata.") from error
    if set(manifest) != {
        "schema_version",
        "eligibility_version",
        "consent_policy",
        "generated_at",
        "filters",
        "summary",
        "sha256",
    }:
        raise PipelineError("Unexpected fields in source manifest.")
    files = verified_files(path, manifest, SOURCE_FILES)
    if parse_json(files["dictionary.json"]) != {
        "features.csv": FEATURE_FIELDS,
        "labels.csv": LABEL_FIELDS,
    }:
        raise PipelineError("Source data dictionary does not match the known schema.")
    features = read_csv(files["features.csv"], FEATURE_FIELDS)
    labels = read_csv(files["labels.csv"], LABEL_FIELDS)

    authorized = {}
    for left, right, lineage in build_dataset_with_lineage(generated, Readiness(), skill):
        if len(authorized) >= MAX_ROWS:
            raise PipelineError("Filter the source export to fit the row limit.")
        key = left["pair_id"]
        if key in authorized:
            raise PipelineError("The eligible source contains duplicate pairs.")
        authorized[key] = Observation(left, right, Lineage(**lineage))
    accepted, rejected = validate_rows(features, labels, authorized, generated)
    require_current_export(manifest)
    issues = []
    if not (reported == len(features) == len(labels) == len(authorized)):
        issues.append("record_count_mismatch")
    if set(authorized) - {row["pair_id"] for row in features}:
        issues.append("missing_authorized_pairs")
    return ValidatedDataset(
        path,
        checksum,
        generated,
        accepted,
        {
            "source_feature_rows": len(features),
            "source_label_rows": len(labels),
            "current_eligible_source_rows": len(authorized),
            "valid_rows": len(accepted),
            "rejected_records": sum(rejected.values()),
            "exclusions": rejected,
            "issues": issues,
            "status": "failed" if rejected or issues else "passed",
        },
    )
