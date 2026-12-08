# Training and selection

Create a Phase 6.2 prepared package for a specific evaluation protocol first. An operator needs an active platform administrator account and an interactive terminal for the password prompt.

```powershell
conda activate skillexpiry
python backend/manage.py ml_model_status
python backend/manage.py train_ml_models --prepared .research-exports/study-chronological --source-export .research-exports/study-source --protocol chronological --dry-run
python backend/manage.py list_ml_models
```

The dry run verifies readiness, performs no fitting and writes no outputs. If genuine data later passes the gate, the explicit write command is:

```powershell
python backend/manage.py train_ml_models --prepared .research-exports/study-chronological --source-export .research-exports/study-source --protocol chronological --output .research-exports/experiment-chronological-v1 --operator admin@example.com
```

There is no readiness bypass. Persistent fitting requires PostgreSQL, a verified live research export, the signed prepared predictor and label schemas, matching rebuilt rows and assignments, a passed leakage audit, and the protected holdout check. Minimum preparation safeguards of 30 rows, 9 participants, and 3 rows per partition cannot be lowered at training time. Training additionally requires at least five distinct participants in each partition for private aggregate reporting.

The default seed is 2026. `--search-size` allows one or two bounded presets per family. Ridge tries alpha 1 and 10. Random forests use 48 or 72 trees, depths 4 or 6, and single-threaded execution. Gradient boosting uses 40 or 64 shallow trees, rates 0.08 or 0.06, and squared-error loss. Preprocessing is fitted anew on training for every trial. Validation chooses the estimator and settings. Test remains closed until the validation winner has met the configured improvement and bias safeguards.

Experiments report validation and test separately. The default approval evidence requires at least 1 percentage point of validation MAE improvement over the best validation baseline and at most 10 points of absolute validation bias. The selected model then must improve on the prespecified comparison baseline on test and stay within the bias bound. The bounds are engineering criteria. They do not establish scientific validity. See the command help for the bounded configuration. [Evaluation details](ML_MODEL_EVALUATION.md)
