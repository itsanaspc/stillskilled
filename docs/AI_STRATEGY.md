# AI strategy

StillSkilled reports actual practice activity and assessment performance. Phase 5 adds a deterministic, uncalibrated retention baseline with provenance and explicit unknown states. The browser-local demo's simulated refresh indicator applies to examples only. [Retention model](RETENTION_MODEL.md)

## Demo methodology

| Days since last logged practice | Displayed risk |
| --- | --- |
| 0–13 | Low |
| 14–27 | Moderate |
| 28 or more | High |
| No practice recorded | Insufficient data |

Demo score trends use the latest sample assessment per skill at each weekly checkpoint and exclude missing scores from averages. The weekly demo assessment chart averages sample attempts made during each week. Current practice ideas are predefined exercises.

## Future evaluation

Define a measurable outcome first, such as a lower score on a repeated practical assessment with a consistent rubric. Establish a consented longitudinal dataset and record the age, quality and type of the available evidence. Compare models against simple time-gap and historical-score baselines using forward-in-time evaluation. Check calibration, difficulty drift, group performance and missing-data behaviour. Use held-out results to select thresholds, document uncertainty, and design an abstention path where evidence is sparse. Provide transparent drivers and let learners correct their practice records. Keep human review for decisions with consequences for employees or students.

Phase 6.1 provides explicit consent, eligible paired outcomes, question overlap and cutoff-aware practice features. Phase 6.2 evaluation should use chronological and user-disjoint holdouts, assess repeat exposure, and compare with simple empirical baselines. The current retention index is a deterministic planning estimate. Phase 6.1 runs no training or model inference. [Data foundation](ML_DATA_FOUNDATION.md) · [Leakage prevention](ML_DATA_LEAKAGE_PREVENTION.md)
