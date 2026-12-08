# Phase 6.2 pipeline security

Only operators with local workspace, database and management command access can prepare or verify packages. Both sources and prepared artifacts must be named direct children of the existing ignored `.research-exports` folder. The frontend and Django do not serve these packages. Linked directories or files, invalid paths, unreadable or oversized files, unsupported versions, invalid schemas and bad digests are rejected.

The loader checks consent and invalidation before reading rows. Unkeyed source hashes catch damage but cannot establish authorization. The preparation pipeline independently reconstructs currently eligible observations, verifies counts and exact row values, and derives cutoff lineage from existing assessment records. A package is rejected if current evidence, practice edits or deletions prevent exact reconstruction. Phase 6.1 exports can be regenerated in that situation. The loader accepts bounded CSV and JSON and has no pickle, Joblib or model deserialization path.

Prepared metadata is signed with an installation-scoped key derived from the Django secret, and checksummed files are published together in a new directory. Prepared verification requires the original source and rechecks it against current eligibility. Key rotation requires regenerating artifacts. Source and output files remain pseudonymous research data. Store them under restricted OS permissions. No exact attempt IDs or direct account identifiers are written to prepared data.

After withdrawal or relevant account erasure, stop using the export and every derived prepared package. Delete controlled copies, notify authorized custodians to remove theirs, and recreate from a fresh export. Verify again before any reuse or handoff. The app cannot revoke copies outside its control. [Consent and withdrawal policy](RESEARCH_CONSENT_POLICY.md)

Phase 6.3 applies these rules to model artifacts and rechecks lineage for approval and inference. It stores a signed JSON numeric representation with a PostgreSQL registry digest. No pickle or Joblib files are consumed. [Model security](ML_MODEL_SECURITY.md)
