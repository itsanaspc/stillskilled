# Experimental model evaluation

Rank validation candidates by MAE, then RMSE, absolute mean bias, family complexity and preset order. Candidates exceeding the bias bound are ineligible. The best validation baseline is fixed before confirmation. A final test report evaluates only the selected model and the three fixed baselines. Candidate or parameter selection never reruns after looking at the test report. Once confirmed, the registry reserves test pairs and attempt references for that protocol, including confirmations that reject the candidate.

Reports use MAE, RMSE, median absolute error, mean bias (prediction minus observation), and R² when the outcome variance supports it. Counts show observations and distinct participants. Signed reports hold honest scores only when evaluation occurred. An empty or blocked dataset produces no fitted artifacts or metrics.

Each prepared protocol has a separate report. Chronological evaluation tests later observations, participant-disjoint evaluation tests grouping separation, and combined evaluation checks both. Compare their results separately before writing an approval note. The subgroup diagnostics describe error across skill categories, difficulties, versions, elapsed windows, baseline score bands, practice and overlap. Privacy rules suppress a breakdown when any displayed group has fewer than five distinct participants. The report includes participant concentration.

Short forms, repeated questions, opt-in selection, practice logging and sparse follow-ups constrain interpretation. MAE and RMSE are errors in percentage points, not classification accuracy. A confirmation supports a limited experiment, not fairness, calibration or generalizability. [Evaluation strategy](ML_EVALUATION_STRATEGY.md)
