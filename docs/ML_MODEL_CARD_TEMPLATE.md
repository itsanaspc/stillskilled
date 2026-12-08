# Experimental assessment model card template

Complete after genuinely observed holdout evaluation. Leave unavailable fields explicitly blank when evidence is absent.

| Field | Record |
| --- | --- |
| Experiment and model version | Registry UUID, signed numeric artifact digest, algorithm and hyperparameters |
| Authorized data | Source and prepared dataset IDs, consent and eligibility policies, collection period |
| Evaluation protocol | Split policy, sample and participant counts, preprocessing fitted on training |
| Target and intended scope | Next comparable assessment score, cutoff, supported forms, graders and ranges |
| Baseline comparison | Validation and held-out MAE and RMSE, bias, median absolute error and R² where defined |
| Subgroup review | Suppressed cells, elapsed windows, practice missingness and repeated-question exposure |
| Limitations | Sampling, form length, memorization, scope, absence of calibrated uncertainty |
| Review | Operator, date, approval state, conditions for retirement or withdrawal invalidation |

Registry approval permits limited experimental use. Preserve the signed comparison and original authorized sources. Discuss outcomes separately for each evaluation protocol. [Registry](ML_MODEL_REGISTRY.md)
