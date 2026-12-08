# Feature engineering

The primary target is the **observed percentage on the next eligible comparable assessment**. The cutoff is the start of that assessment. Observed score change is exported separately as an exploratory target. A short assessment score measures performance on its form, with limited scope and possible repeated-question familiarity. Self-reports and the Phase 5 time-decay index remain outside the targets.

| Predictor | Source and temporal availability | Missing handling |
| --- | --- | --- |
| Baseline score | An authoritative assessment result completed before cutoff | Reject |
| Baseline coverage | Answered questions divided by assigned baseline questions, complete before cutoff | Reject |
| Elapsed days | Baseline completion to follow-up start, known at cutoff | Reject |
| Practice session count and minutes | Stored records whose event, creation and last edit precede cutoff | Preserve unknowns as null |
| Days since recorded practice | Last eligible stored practice, observed before cutoff | Preserve unknown as null |
| Interval and last-practice availability flags | Derived from the presence of eligible records | Populate explicitly as 0 or 1 |
| Difficulty | Frozen published assessment metadata, available before cutoff | Reject invalid values |

The versioned registry also names fields kept outside the predictor matrix. Participant, track and pair keys are isolated in grouping data. Catalogue and assessment version IDs, grader metadata and question overlap support validation, grouping or diagnostics. Follow-up coverage and outcome date are excluded from predictors. Prior attempt counts, historical performance summaries, mutable taxonomy labels and derived evidence quality are omitted until reliable cutoff-aware sources are available.

Phase 6.1 exports unknown practice as blank fields. Missing records cannot establish inactivity. An observation of zero, where a future schema supports it, can be represented separately from unknown history. [Preprocessing](ML_PREPROCESSING.md)
