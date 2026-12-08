# Research dataset dictionary

Each export includes `dictionary.json` with a definition for every column and `manifest.json` with the schema, eligibility policy, consent policy, UTC generation time, filters, aggregate report and SHA-256 file checksums.

| File | Contents |
| --- | --- |
| `features.csv` | Pseudonymous pair, participant and tracked-skill keys, catalogue skill ID, assessment version ID, difficulty, grader, UTC cutoff date, baseline percentage and coverage, elapsed days, question overlap and recorded practice features. |
| `labels.csv` | Pair key, observed follow-up percentage, number of answered questions and UTC outcome availability date. |
| `dictionary.json` | Per-column meanings, units and missingness. |
| `manifest.json` | Dataset version, policy and run metadata with aggregate counts. |

The join key is `pair_id`. Group by `participant` for holdouts. Keys are installation-scoped HMAC pseudonyms derived with domain separation. A secret-key rotation breaks grouping across exports. Keep the grouping key and dates out of ordinary model inputs unless explicitly justified. Empty practice fields mean no eligible record was available. The outcome quality column in the labels file is for analysis of selection and measurement. Use the observed percentage as a candidate label. Neither the participant's original account ID nor direct identifiers or free text are present.
