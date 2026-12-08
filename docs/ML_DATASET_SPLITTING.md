# Evaluation splits

All protocols generate deterministic train, validation and test partitions. The default validation and test shares are 0.2 each. These are shares of distinct UTC cutoff days for time-based evaluation and shares of participants for group evaluation. Sizes can vary due to whole groups or purging.

- **Chronological.** Sort distinct cutoff days and place boundaries at the start of the first validation day and first test day, UTC. An observation window runs from baseline attempt start through follow-up label availability. Remove a window that starts before its partition's left boundary or has a label at or after its right boundary, including the optional purge gap. This also prevents earlier labels from leaking into later evaluation. A person can recur in this protocol. Shared attempts across partitions always fail the audit.
- **User-disjoint.** Rank pseudonymous participants by a stable hash of the configured seed and participant key. Keep every row for a participant together. Calendar windows can overlap across different people because this protocol evaluates generalization to new people.
- **Combined.** Intersect chronological assignment and deterministic participant assignment. Discard rows whose assignments disagree. This deliberately trades sample size for both guarantees. Inspect counts and consider a later enrolment design if few rows survive.

The audit checks duplicate pair assignments, shared attempts, temporal order, and person-level disjointness where applicable. It works with exact server-side lineage. The output grouping file contains row positions, pseudonyms and partition assignments. Exact attempt timestamps and raw internal attempt IDs remain in memory.

The CLI defaults to an exploratory gate of 30 eligible rows, 9 participants and 3 rows per partition. You can change these thresholds, fractions and seed; no protocol guarantees a viable split. [Training readiness](ML_TRAINING_READINESS.md)
