from collections import Counter, defaultdict

PRIVACY_MIN = 5


def private_histogram(rows, category):
    groups = defaultdict(set)
    counts = Counter()
    for row in rows:
        group = str(category(row))
        counts[group] += 1
        groups[group].add(row.participant)
    if not counts:
        return {"status": "no_data", "counts": {}}
    if any(len(people) < PRIVACY_MIN for people in groups.values()):
        return {"status": "suppressed", "counts": {}}
    return {"status": "available", "counts": dict(sorted(counts.items()))}


def elapsed_band(value):
    if value < 7:
        return "1 to <7 days"
    if value < 30:
        return "7 to <30 days"
    if value < 90:
        return "30 to <90 days"
    return "90+ days"


def score_band(score):
    if score < 50:
        return "0 to <50"
    if score < 75:
        return "50 to <75"
    return "75 to 100"


def change_band(row):
    delta = row.label["followup_score"] - row.features["baseline_score"]
    return "decreased" if delta < 0 else "increased" if delta > 0 else "unchanged"


def overlap_band(row):
    shared = row.features["repeated_questions"]
    assigned = row.features["followup_assigned_questions"]
    return "full" if shared == assigned else "partial" if shared else "none"


def practice_band(row):
    value = row.features["practice_minutes_between"]
    if value is None:
        return "unknown"
    if value == 0:
        return "zero recorded"
    if value < 60:
        return "1 to <60 minutes"
    return "60+ minutes"


def aggregate(rows):
    people = Counter(row.participant for row in rows)
    missing = {}
    for field in (
        "practice_sessions_between",
        "practice_minutes_between",
        "days_since_last_recorded_practice",
    ):
        table = private_histogram(
            rows, lambda row: "missing" if row.features[field] is None else "available"
        )
        missing[field] = {
            "status": table["status"],
            "rate": round(table["counts"].get("missing", 0) / len(rows), 4)
            if table["status"] == "available"
            else None,
        }
    concentration = None
    if len(people) >= PRIVACY_MIN:
        concentration = {
            "largest_share": round(max(people.values()) / len(rows), 4),
            "concentration_index": round(
                sum((count / len(rows)) ** 2 for count in people.values()), 4
            ),
        }
    return {
        "eligible_observations": len(rows),
        "unique_participants": len(people),
        "unique_skills": len({row.features["catalogue_skill"] for row in rows}),
        "privacy_minimum_distinct_participants_per_cell": PRIVACY_MIN,
        "distributions": {
            "assessment_version": private_histogram(
                rows, lambda row: row.features["assessment_version"]
            ),
            "difficulty": private_histogram(rows, lambda row: row.features["difficulty"]),
            "baseline_score": private_histogram(
                rows, lambda row: score_band(row.features["baseline_score"])
            ),
            "followup_score": private_histogram(
                rows, lambda row: score_band(row.label["followup_score"])
            ),
            "observed_score_change": private_histogram(rows, change_band),
            "elapsed_time": private_histogram(
                rows, lambda row: elapsed_band(row.features["elapsed_days"])
            ),
            "recorded_practice": private_histogram(rows, practice_band),
            "question_overlap": private_histogram(rows, overlap_band),
        },
        "missing_rates": missing,
        "participant_concentration": concentration,
        "sampling_limitations": [
            "Opt-in and repeated completion select a subset of members.",
            "Same-form exposure may reflect memorization instead of transfer.",
            "Recorded practice cannot establish whether other practice occurred.",
            "Group counts and engineering thresholds do not establish scientific adequacy.",
        ],
    }


def readiness(dataset, partitioned, leakage, policy):
    rows = dataset.observations
    diagnostics = aggregate(rows)
    reasons = []
    if dataset.quality["status"] != "passed":
        state, reasons = "data_quality_failure", ["source_validation_failed"]
    elif not rows:
        state, reasons = "no_data", ["zero_eligible_observations"]
    else:
        if len(rows) < policy.minimum_rows:
            reasons.append("too_few_observations")
        if diagnostics["unique_participants"] < policy.minimum_participants:
            reasons.append("too_few_participants")
        if len({row.label["followup_score"] for row in rows}) < 2:
            reasons.append("no_observed_outcome_variation")
        if len({elapsed_band(row.features["elapsed_days"]) for row in rows}) < 2:
            reasons.append("limited_elapsed_time_coverage")
        if all(row.features["practice_between_status"] == "unknown" for row in rows):
            reasons.append("no_observed_interval_practice")
        if reasons:
            state = "insufficient_data"
        elif leakage["status"] == "failed" or partitioned.issues:
            state = "invalid_evaluation_splits"
            reasons = partitioned.issues + leakage["issues"]
        elif len({row.label["followup_score"] for row in partitioned.partitions["train"]}) < 2:
            state, reasons = "invalid_evaluation_splits", ["no_training_outcome_variation"]
        else:
            state = "ready_for_exploratory_experiments"
    return {
        "state": state,
        "reasons": reasons,
        "training_blocked": state != "ready_for_exploratory_experiments",
        "consent_verified_at_ingestion": True,
        "skill_coverage": diagnostics["unique_skills"],
        "assessment_version_coverage": len({row.features["assessment_version"] for row in rows}),
        "engineering_gate_only": True,
    }, diagnostics
