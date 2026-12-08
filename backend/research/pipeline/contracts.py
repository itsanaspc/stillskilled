from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from re import fullmatch

FEATURE_VERSION = "features-v1"
PREPROCESSING_VERSION = "unfitted-column-transformer-v1"
SPLIT_VERSION = "window-and-participant-v1"
PREPARED_VERSION = "prepared-v1"
PRIMARY_TARGET = "Observed percentage on the subsequent eligible comparable assessment"
PREDICTION_CUTOFF = "Start of the follow-up assessment"
MAX_ROWS = 100_000
MAX_FILE_BYTES = 64 * 1024 * 1024


class PipelineError(ValueError):
    """Controlled operator error without row data."""


@dataclass(frozen=True)
class Lineage:
    baseline_attempt: int
    followup_attempt: int
    window_start: datetime
    baseline_end: datetime
    cutoff: datetime
    label_at: datetime
    scope: str


@dataclass(frozen=True)
class Observation:
    features: dict
    label: dict
    lineage: Lineage

    @property
    def key(self):
        return self.features["pair_id"]

    @property
    def participant(self):
        return self.features["participant"]


@dataclass(frozen=True)
class Feature:
    name: str
    dtype: str
    source: str
    available: str
    missing: str
    transform: str
    role: str
    description: str


def feature(name, dtype, source, available, missing, transform, role, description):
    return Feature(name, dtype, source, available, missing, transform, role, description)


BEFORE = "before_cutoff"
AT = "at_cutoff"
AFTER = "after_cutoff"
REQUIRED = "reject"
UNKNOWN = "keep_null"
PREDICTOR = "predictor"

FEATURES = (
    feature(
        "baseline_score",
        "number",
        "baseline_score",
        BEFORE,
        REQUIRED,
        "identity",
        PREDICTOR,
        "Observed baseline assessment percentage.",
    ),
    feature(
        "baseline_coverage",
        "number",
        "baseline_answered/baseline_questions",
        BEFORE,
        REQUIRED,
        "ratio",
        PREDICTOR,
        "Fraction of baseline questions answered.",
    ),
    feature(
        "elapsed_days",
        "number",
        "baseline completion and follow-up start",
        AT,
        REQUIRED,
        "identity",
        PREDICTOR,
        "Days from baseline completion to prediction cutoff.",
    ),
    feature(
        "practice_sessions_between",
        "number",
        "cutoff-verified practice logs",
        BEFORE,
        UNKNOWN,
        "identity",
        PREDICTOR,
        "Count of available records between baseline and cutoff.",
    ),
    feature(
        "practice_minutes_between",
        "number",
        "cutoff-verified practice logs",
        BEFORE,
        UNKNOWN,
        "identity",
        PREDICTOR,
        "Minutes in available records between baseline and cutoff.",
    ),
    feature(
        "days_since_last_recorded_practice",
        "number",
        "cutoff-verified practice logs",
        BEFORE,
        UNKNOWN,
        "identity",
        PREDICTOR,
        "Elapsed days since last available recorded practice.",
    ),
    feature(
        "practice_between_unknown",
        "flag",
        "practice_between_status",
        BEFORE,
        REQUIRED,
        "missing flag",
        PREDICTOR,
        "No interval practice observations available.",
    ),
    feature(
        "last_practice_unknown",
        "flag",
        "days_since_last_recorded_practice",
        BEFORE,
        REQUIRED,
        "missing flag",
        PREDICTOR,
        "No eligible practice timestamp available.",
    ),
    feature(
        "difficulty",
        "category",
        "published assessment version",
        BEFORE,
        REQUIRED,
        "encode",
        PREDICTOR,
        "Pinned assessment difficulty.",
    ),
)

NON_FEATURES = (
    feature(
        "pair_id",
        "key",
        "pseudonymous join key",
        AT,
        REQUIRED,
        "separate file",
        "grouping",
        "Links the feature row to its label and split.",
    ),
    feature(
        "participant",
        "key",
        "installation-scoped pseudonym",
        BEFORE,
        REQUIRED,
        "separate file",
        "grouping",
        "Enforces person-level grouping.",
    ),
    feature(
        "tracked_skill",
        "key",
        "tracked skill pseudonym",
        BEFORE,
        REQUIRED,
        "separate file",
        "grouping",
        "Tracks longitudinal sequences.",
    ),
    feature(
        "catalogue_skill",
        "identifier",
        "public catalogue",
        BEFORE,
        REQUIRED,
        "aggregate only",
        "diagnostic",
        "Skill coverage.",
    ),
    feature(
        "assessment_version",
        "identifier",
        "published assessment",
        BEFORE,
        REQUIRED,
        "aggregate only",
        "diagnostic",
        "Version coverage.",
    ),
    feature(
        "grading_version",
        "identifier",
        "published grading policy",
        BEFORE,
        REQUIRED,
        "validation only",
        "diagnostic",
        "Comparable grader policy.",
    ),
    feature(
        "prediction_cutoff_utc_date",
        "date",
        "follow-up start",
        AT,
        REQUIRED,
        "split only",
        "diagnostic",
        "UTC cutoff date.",
    ),
    feature(
        "repeated_questions",
        "count",
        "assigned question intersection",
        AT,
        REQUIRED,
        "aggregate only",
        "diagnostic",
        "Possible familiarity bias.",
    ),
    feature(
        "followup_assigned_questions",
        "count",
        "follow-up form",
        AT,
        REQUIRED,
        "aggregate only",
        "diagnostic",
        "Denominator of overlap.",
    ),
    feature(
        "followup_answered",
        "count",
        "follow-up result",
        AFTER,
        REQUIRED,
        "eligibility only",
        "diagnostic",
        "Label coverage.",
    ),
    feature(
        "label_available_utc_date",
        "date",
        "follow-up result",
        AFTER,
        REQUIRED,
        "split only",
        "diagnostic",
        "UTC date of label availability.",
    ),
    feature(
        "followup_score",
        "number",
        "follow-up result",
        AFTER,
        REQUIRED,
        "identity",
        "primary target",
        PRIMARY_TARGET,
    ),
    feature(
        "observed_score_change",
        "number",
        "follow-up score less baseline score",
        AFTER,
        REQUIRED,
        "difference",
        "exploratory target",
        "Percentage point change.",
    ),
)

PREDICTOR_NAMES = tuple(field.name for field in FEATURES)
NUMERIC = tuple(field.name for field in FEATURES if field.dtype == "number")
FLAGS = tuple(field.name for field in FEATURES if field.dtype == "flag")
CATEGORICAL = tuple(field.name for field in FEATURES if field.dtype == "category")


def engineer(observation):
    return engineer_features(observation.features)


def engineer_features(row):
    return {
        "baseline_score": row["baseline_score"],
        "baseline_coverage": row["baseline_answered"] / row["baseline_questions"],
        "elapsed_days": row["elapsed_days"],
        "practice_sessions_between": row["practice_sessions_between"],
        "practice_minutes_between": row["practice_minutes_between"],
        "days_since_last_recorded_practice": row["days_since_last_recorded_practice"],
        "practice_between_unknown": int(row["practice_between_status"] == "unknown"),
        "last_practice_unknown": int(row["days_since_last_recorded_practice"] is None),
        "difficulty": row["difficulty"],
    }


def targets(observation):
    score = observation.label["followup_score"]
    return {
        "followup_score": score,
        "observed_score_change": round(score - observation.features["baseline_score"], 2),
    }


def integer(value):
    if not isinstance(value, str) or not fullmatch(r"0|[1-9][0-9]{0,18}", value):
        raise PipelineError("invalid_integer")
    number = int(value)
    if number > 2**63 - 1:
        raise PipelineError("invalid_integer")
    return number


def number(value, low=0, high=10_000_000):
    if not isinstance(value, str) or len(value) > 40:
        raise PipelineError("invalid_number")
    try:
        parsed = Decimal(value)
    except InvalidOperation as error:
        raise PipelineError("invalid_number") from error
    if not parsed.is_finite() or not low <= parsed <= high:
        raise PipelineError("invalid_number")
    return float(parsed)


def day(value):
    if not isinstance(value, str) or not fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise PipelineError("invalid_date")
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise PipelineError("invalid_date") from error


def pipeline_window_valid(lineage):
    return (
        all(
            stamp.utcoffset() == timedelta(0)
            for stamp in (
                lineage.window_start,
                lineage.baseline_end,
                lineage.cutoff,
                lineage.label_at,
            )
        )
        and lineage.window_start < lineage.baseline_end
        and lineage.baseline_end + timedelta(days=1) <= lineage.cutoff < lineage.label_at
        and lineage.baseline_attempt != lineage.followup_attempt
    )
