# AI strategy

The Phase 1 refresh indicator is a simulated heuristic. The interface labels risk as estimated and displays assessment scores separately.

## Current methodology

| Days since last logged practice | Displayed risk |
| --- | --- |
| 0–13 | Low |
| 14–27 | Moderate |
| 28 or more | High |
| No practice recorded | Insufficient data |

The next recommended practice date is 14 calendar days after the latest session. For new skills, the app recommends an initial practice session. The refresh queue prioritises the earliest recommended date. Score trends use the latest available assessment per skill at each weekly checkpoint and exclude missing scores from averages. The weekly assessment chart averages attempts made during each week.

## Future evaluation

Define a measurable outcome first, such as a lower score on a repeated practical assessment with a consistent rubric. Establish a consented longitudinal dataset and record the age, quality and type of the available evidence. Compare models against simple time-gap and historical-score baselines using forward-in-time evaluation. Check calibration, difficulty drift, group performance and missing-data behaviour. Use held-out results to select thresholds, document uncertainty, and design an abstention path where evidence is sparse. Provide transparent drivers and let learners correct their practice records. Keep human review for decisions with consequences for employees or students.

Phase 1 uses no training jobs, model inference or external AI services.
