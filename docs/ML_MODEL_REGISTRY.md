# Model registry

The research app stores experiment status, model version checksum, signed manifest checksum, protocol, verified source cutoff, prepared dataset ID, operator and approval in PostgreSQL. The private project export directory contains the signed manifest and, for a successful confirmation, a numeric model JSON file. The manifest records lineage, dependencies, schemas, configuration, comparison results, scope and limitations. Holdout reservations are keyed HMAC digests without raw assessment attempt IDs.

Candidate trials remain in the experiment report. Persistent states are **evaluated**, **rejected**, **approved**, **retired**, and **invalidated**. An evaluated model is not active. Approval requires a currently valid prepared and source package, passed leakage checks, successful comparisons, supported features, documented limitations, a review note, and an authenticated active platform administrator. Synthetic test artifacts cannot be approved. Only one model can be approved globally.

```powershell
python backend/manage.py list_ml_models
python backend/manage.py evaluate_ml_models <experiment-id> --operator admin@example.com
python backend/manage.py approve_ml_model <experiment-id> --operator admin@example.com --review-note "Document the validation protocols, outcome limits and supported scope."
python backend/manage.py invalidate_ml_model <experiment-id> --operator admin@example.com
python backend/manage.py invalidate_ml_model <experiment-id> --operator admin@example.com --retire
```

Evaluation reads the existing verified aggregate report. It does not rescore test rows. The platform admin exposes read-only experiment details, a verified aggregate report and a prediction/training status view. Registry metadata, signed artifacts and original prepared/source packages must remain available together. [Artifact security](ML_MODEL_SECURITY.md)
