# Training readiness

| State | Meaning |
| --- | --- |
| No data | A validated source has zero eligible observations. |
| Insufficient data | Engineering counts, outcome variation, elapsed-time coverage or observed practice are missing. |
| Data quality failure | The source is invalidated, corrupted, inconsistent or differs from currently eligible records. |
| Invalid evaluation splits | A partition is empty or too small, training outcomes are constant, or the split audit found leakage. |
| Ready for exploratory experiments | Validation, privacy, variation and partition checks passed. Scientific suitability still calls for independent review. |

Defaults of 30 eligible observations, 9 participants and 3 observations per partition are engineering safeguards. The gate also checks outcome variation, at least two elapsed-time bands, at least some observed interval practice, and valid independent evaluation. Reports include coverage by skill and assessment version. Choosing relaxed engineering values cannot establish statistical power or validity.

Phase 6.3 verifies the signed source and rebuilt prepared partitions again before fitting. It does not accept preparation thresholds below those defaults and also requires five distinct participants per partition for evaluation privacy. A live no-data state blocks fitting before any estimator is constructed. [Training workflow](ML_MODEL_TRAINING.md)

Restricted diagnostics include score, score change, timing, practice, missingness, difficulty, version and question overlap distributions. They suppress a histogram when any cell represents fewer than five distinct participants so a small cell cannot be inferred from the other counts. Participant concentration summaries use a five-participant minimum. Restricted reports retain headline counts for operational readiness. The current expected live state is zero pairs and blocked. Use `--require-ready` to signal a blocked state to local automation. [Operator commands](DATASET_READINESS.md)
