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

Phase 6.1 provides optional consent and eligible paired outcomes. Phase 6.2 verifies exports and audits evaluation partitions. Phase 6.3 adds genuinely gated experiment fitting, baseline comparison and explicit model approval. The live cohort has no eligible pairs and no approved model. The existing retention index remains a deterministic planning estimate. [Pipeline architecture](ML_PIPELINE_ARCHITECTURE.md) · [Experiment engine](ML_EXPERIMENT_ENGINE.md)

## Phase 6.4 operational personalization

The learning planner ranks resource, practice, topic review and assessment candidates with the deterministic `learning-v1` policy. It uses research-independent workspace signals. The assessment prediction registry and its consent, approval and invalidation controls remain separate. No model is used to plan learning in this phase. See [Learning recommendation engine](LEARNING_RECOMMENDATION_ENGINE.md).
