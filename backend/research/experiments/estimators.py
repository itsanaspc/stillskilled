from dataclasses import dataclass
from math import isfinite
from statistics import mean, median

from research.pipeline.contracts import PipelineError, engineer
from research.pipeline.diagnostics import elapsed_band, overlap_band, practice_band, score_band
from research.pipeline.preprocessing import make_preprocessor, predictor_frame

BASELINES = ("last_observed", "training_mean", "elapsed_linear")
CANDIDATES = ("ridge", "random_forest", "gradient_boosting")
PRIVACY_MIN = 5
GRIDS = {
    "ridge": ({"alpha": 1.0}, {"alpha": 10.0}),
    "random_forest": (
        {"n_estimators": 48, "max_depth": 4, "min_samples_leaf": 3},
        {"n_estimators": 72, "max_depth": 6, "min_samples_leaf": 3},
    ),
    "gradient_boosting": (
        {"n_estimators": 40, "max_depth": 2, "learning_rate": 0.08, "min_samples_leaf": 3},
        {"n_estimators": 64, "max_depth": 2, "learning_rate": 0.06, "min_samples_leaf": 3},
    ),
}


@dataclass(frozen=True)
class ExperimentConfig:
    seed: int = 2026
    search_size: int = 2
    minimum_improvement: float = 1.0
    maximum_bias: float = 10.0

    def __post_init__(self):
        if (
            type(self.seed) is not int
            or not 0 <= self.seed < 2**32
            or type(self.search_size) is not int
            or self.search_size not in (1, 2)
            or not isfinite(self.minimum_improvement)
            or not 0.1 <= self.minimum_improvement <= 100
            or not isfinite(self.maximum_bias)
            or not 0 < self.maximum_bias <= 10
        ):
            raise PipelineError(
                "Use a valid seed, a search size of one or two, and bounded comparison criteria."
            )


def metrics(observed, predictions, participants):
    values = list(map(float, observed))
    predicted = list(map(float, predictions))
    people = set(participants)
    if not values or len(values) != len(predicted) or not all(map(isfinite, values + predicted)):
        raise PipelineError(
            "Metrics require nonempty, aligned, finite observations and predictions."
        )
    errors = [p - y for y, p in zip(values, predicted, strict=True)]
    squared = mean(error**2 for error in errors)
    center = mean(values)
    variance = mean((value - center) ** 2 for value in values)
    return {
        "observations": len(values),
        "participants": len(people),
        "mae": mean(map(abs, errors)),
        "rmse": squared**0.5,
        "median_absolute_error": median(map(abs, errors)),
        "mean_bias": mean(errors),
        "r_squared": 1 - squared / variance if len(values) >= 2 and variance > 0 else None,
    }


def baseline_functions(training):
    observed = [row.label["followup_score"] for row in training]
    elapsed = [row.features["elapsed_days"] for row in training]
    x_center, center = mean(elapsed), mean(observed)
    spread = sum((value - x_center) ** 2 for value in elapsed)
    slope = (
        sum(
            (value - x_center) * (score - center)
            for value, score in zip(elapsed, observed, strict=True)
        )
        / spread
        if spread
        else 0.0
    )
    return {
        "last_observed": lambda row: row.features["baseline_score"],
        "training_mean": lambda row: center,
        "elapsed_linear": lambda row: center + slope * (row.features["elapsed_days"] - x_center),
    }


def candidate(algorithm, parameters, seed):
    from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
    from sklearn.linear_model import Ridge
    from sklearn.pipeline import Pipeline

    if algorithm == "ridge":
        estimator = Ridge(**parameters)
    elif algorithm == "random_forest":
        estimator = RandomForestRegressor(n_jobs=1, random_state=seed, **parameters)
    elif algorithm == "gradient_boosting":
        estimator = GradientBoostingRegressor(loss="squared_error", random_state=seed, **parameters)
    else:
        raise PipelineError("Unsupported candidate algorithm.")
    preprocessing = make_preprocessor().set_params(categorical__sparse_output=False)
    return Pipeline([("preprocessing", preprocessing), ("regression", estimator)])


def measured(rows, predicted):
    return metrics(
        (row.label["followup_score"] for row in rows), predicted, (row.participant for row in rows)
    )


def rank(result):
    return result["mae"], result["rmse"], abs(result["mean_bias"])


def select_on_validation(training, validation, config):
    train_features = predictor_frame([engineer(row) for row in training])
    validation_features = predictor_frame([engineer(row) for row in validation])
    labels = [row.label["followup_score"] for row in training]
    baselines = baseline_functions(training)
    baseline_scores = {
        name: measured(validation, (function(row) for row in validation))
        for name, function in baselines.items()
    }
    best_baseline = min(
        BASELINES, key=lambda name: (*rank(baseline_scores[name]), BASELINES.index(name))
    )
    trials, winner, best_model = [], None, None
    for algorithm in CANDIDATES:
        for position, params in enumerate(GRIDS[algorithm][: config.search_size]):
            model = candidate(algorithm, params, config.seed)
            model.fit(train_features, labels)
            score = measured(validation, model.predict(validation_features))
            trial = {
                "algorithm": algorithm,
                "hyperparameters": params,
                "validation": score,
                "preset": position + 1,
            }
            trials.append(trial)
            if abs(score["mean_bias"]) > config.maximum_bias:
                continue
            order = (*rank(score), CANDIDATES.index(algorithm), position)
            if winner is None or order < winner[0]:
                winner, best_model = (order, trial), model
    selected = winner[1] if winner else None
    improvement = (
        baseline_scores[best_baseline]["mae"] - selected["validation"]["mae"] if selected else None
    )
    return (
        best_model,
        baselines,
        {
            "criterion": "validation_mae_then_rmse_bias_complexity",
            "baselines": baseline_scores,
            "comparison_baseline": best_baseline,
            "trials": trials,
            "selected": selected,
            "validation_mae_improvement": improvement,
            "eligible_for_confirmation": improvement is not None
            and improvement >= config.minimum_improvement,
        },
    )


def group_diagnostics(rows, predictions, skill_categories):
    def baseline_band(row):
        return score_band(row.features["baseline_score"])

    groupers = {
        "skill_category": lambda row: skill_categories.get(
            row.features["catalogue_skill"], "unknown"
        ),
        "difficulty": lambda row: row.features["difficulty"],
        "assessment_version": lambda row: str(row.features["assessment_version"]),
        "elapsed_time": lambda row: elapsed_band(row.features["elapsed_days"]),
        "baseline_score": baseline_band,
        "recorded_practice": practice_band,
        "question_overlap": overlap_band,
    }
    diagnostics = {}
    for field, classify in groupers.items():
        groups = {}
        for row, prediction in zip(rows, predictions, strict=True):
            groups.setdefault(classify(row), []).append((row, prediction))
        if any(
            len({row.participant for row, _ in group}) < PRIVACY_MIN for group in groups.values()
        ):
            diagnostics[field] = {"status": "suppressed"}
        else:
            diagnostics[field] = {
                label: measured([row for row, _ in group], [value for _, value in group])
                for label, group in sorted(groups.items())
            }
    counts = {}
    for row in rows:
        counts[row.participant] = counts.get(row.participant, 0) + 1
    diagnostics["participant_concentration"] = (
        {
            "largest_share": max(counts.values()) / len(rows),
            "concentration_index": sum((n / len(rows)) ** 2 for n in counts.values()),
        }
        if len(counts) >= PRIVACY_MIN
        else {"status": "suppressed"}
    )
    return diagnostics


def confirm_on_test(model, baselines, validation_report, held_out, config, skill_categories):
    predicted = model.predict(predictor_frame([engineer(row) for row in held_out]))
    selected_score = measured(held_out, predicted)
    comparisons = {
        name: measured(held_out, (function(row) for row in held_out))
        for name, function in baselines.items()
    }
    baseline = validation_report["comparison_baseline"]
    improvement = comparisons[baseline]["mae"] - selected_score["mae"]
    return {
        "selected_model": selected_score,
        "baselines": comparisons,
        "comparison_baseline": baseline,
        "test_mae_improvement": improvement,
        "passed_confirmation": improvement > 0
        and abs(selected_score["mean_bias"]) <= config.maximum_bias,
        "diagnostics": group_diagnostics(held_out, predicted, skill_categories),
    }
