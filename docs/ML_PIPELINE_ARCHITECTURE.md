# Phase 6.2 data preparation

Phase 6.2 builds on the Phase 6.1 research export. Django serves the same member and admin interfaces. Operators run validation and preparation locally using the existing database configuration.

1. Read the Phase 6.1 manifest and verify its schema, eligibility and consent policy. Check current invalidation status before opening rows.
2. Read bounded CSV and JSON files, check SHA-256 digests, and validate columns, keys, counts, coverage and ranges.
3. Reconstruct eligible records using the existing research query at the recorded export instant and under current consent safeguards. Match each field and label with the authorized source. Recover exact attempt, prediction and label timestamps in memory. Existing exports still use the same schema.
4. Use the feature allowlist, assign evaluation partitions and audit availability, identity overlap, attempt overlap and temporal boundaries. Calculate privacy-limited diagnostics and the readiness decision.
5. On an explicit write request, publish a prepared package containing a feature registry, an unfitted preprocessing specification and an aggregate report. When the gate passes, add ordered feature, label, exploratory-target and grouping CSVs.

The four management commands emit JSON. Validation failures report exclusion counts without row identifiers. Unauthorized or corrupted sources cannot create a prepared package. An empty or insufficient source can create a metadata-only package. `--dry-run` creates no files.

## Reproducibility

A prepared manifest records format versions, source identity and manifest checksum, policy and split arguments, target, cutoffs, counts, exclusions, readiness, and file digests. The dataset ID is content-derived from the source manifest, policy and output files. A retry with the same source and policy yields the same dataset ID and file hashes. Generation time is recorded separately. The manifest is signed using an installation-scoped HMAC. The original source export is required when verifying a prepared package. [Pipeline security](ML_PIPELINE_SECURITY.md) · [Operator commands](DATASET_READINESS.md)
