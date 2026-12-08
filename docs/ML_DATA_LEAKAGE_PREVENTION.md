# Preventing leakage in the preparation pipeline

At prediction time, use only data available before follow-up start. The pipeline checks practice event, creation and last edit timestamps. A late upload or a row edited after cutoff is omitted because the current database cannot reconstruct its former value. Deleted rows cannot be reconstructed. Treat unknown practice as unobserved.

- Forecast a measured follow-up score or prespecified change in comparable scores. Keep outcome score, follow-up answer coverage, and outcome availability date out of features. Do not train on the Phase 5 relative index as a label. Fit preprocessing and tuning only within permitted training windows.
- Split on calendar time. Require training outcome dates to precede the start of the evaluation feature window, with an appropriate purge gap. UTC dates have day-level granularity, so exclude boundary-day overlap conservatively.
- Keep a separate user-disjoint test for generalization to new participants. Group across tracked skills by the participant pseudonym. Deduplicate pair keys, group rows that share attempts, and prevent repeated or closely related question banks from bridging unsupported claims.
- Keep assessment versions and grading rules fixed within eligible comparisons. Analyse repeated-question overlap as potential memorization. Collect independent parallel forms with reviewed objectives before evaluating transfer across versions.
- Compare with the last score and a simple time-gap baseline. Report percentage-point MAE, error by gap, coverage and participant-level uncertainty if the data supports it. Assess selection and missingness before interpreting performance.

Phase 6.1 does not train a model or estimate model accuracy. [Existing retention validation plan](RETENTION_VALIDATION_PLAN.md)

Phase 6.2 implements source reconciliation, predictor allowlisting, exact temporal windows and split overlap audits. It keeps question overlap in diagnostics and leaves preprocessing unfitted. An empty dataset has no applicable split audit and the training gate stays blocked. [Dataset splitting](ML_DATASET_SPLITTING.md) · [Preprocessing](ML_PREPROCESSING.md)
