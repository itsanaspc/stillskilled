# Experimental evaluation strategy

After collecting qualifying longitudinal observations, verify that population, skill coverage and outcome variation support the research question. The Phase 6.3 runner implements persistence, a training-set mean, an elapsed-time baseline, and bounded presets for Ridge, random forest and gradient boosting. Freeze the protocol and comparison rules before examination of the holdout.

Use a prepared package that passes current consent and integrity verification. Read `features.csv`, `labels.csv` and `groups.csv` in the same manifest-defined order. Supply the explicit partition from the grouping file. Never pass the grouping table to a predictor. Fit preprocessing and model selection inside the training partitions. Reserve test labels for the final comparison.

Use MAE and RMSE in assessment percentage points. Report R-squared where target variation makes it meaningful and compare error with simple baselines. Examine performance across skills, elapsed-time bands and user-disjoint evaluation. Assess participant concentration, missingness and full question overlap. Suppress groups that would disclose small cohorts. Keep results scoped to the observed comparable quiz outcome. The live experiment remains blocked with no real fitted candidate or scores. [Dataset splitting](ML_DATASET_SPLITTING.md) · [Implemented evaluation](ML_MODEL_EVALUATION.md)
