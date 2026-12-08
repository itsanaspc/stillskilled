# Model artifact security

Operator-managed training uses the existing OS-restricted workspace and PostgreSQL research cohort. Training, approval and lifecycle changes additionally verify an active platform administrator through a masked password prompt. HTTP requests cannot start training or approve models. Staff views expose aggregate metadata only.

Artifacts live in a named direct child of `.research-exports`, which is excluded from Git and denied by the local application file server. The registry rejects linked paths and untrusted manifests. It verifies a SHA-256 digest stored in PostgreSQL, an installation-scoped HMAC on the expected manifest fields, and checksums for its declared files. The prepared and source artifacts are rechecked for current consent, integrity and exact authoritative lineage.

Inference uses a constrained JSON representation of numeric preprocessing, linear weights or bounded trees. It reads no Joblib or pickle payload, imports no dynamic code from artifacts, and accepts no filesystem path from a member request. The application can start and report unavailability without the optional numerical dependencies. The project does not distribute a model-serving process. [Invalidation](ML_MODEL_INVALIDATION.md)
