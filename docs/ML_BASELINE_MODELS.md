# Comparison baselines

Every eligible experiment compares three baselines using the same prepared partitions and observed next-score target.

| Baseline | Calculation | Limitation |
| --- | --- | --- |
| Last observed score | Predict the previous eligible assessment's observed score. | Assumes persistence of the last measurement. |
| Training mean | Predict the mean follow-up score from training rows. | Ignores individual baseline and timing differences. |
| Elapsed-time linear | Fit a straight line from elapsed days to follow-up score with training rows only. An invariant training elapsed interval yields a constant mean. | A linear time association can extrapolate outside the observed range and is descriptive. |

The elapsed-time baseline uses recorded assessment scores and elapsed days. It does not use the experimental retention index or its assumed half-life. Predictions and metrics operate on raw numeric values in percentage-point units. Baselines and model candidates share the same outcome and provenance checks. [Evaluation](ML_MODEL_EVALUATION.md)
