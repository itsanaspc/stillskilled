# Competency evidence

| Record | Meaning |
| --- | --- |
| Portfolio proficiency | An editable self-reported rating on a five-level scale |
| Practice history | Activity reported by the member for a tracked skill |
| Self-reported evidence | A dated level from 1 to 5, independent of the current portfolio rating |
| Assessment evidence | A rounded percentage observation from a specific server-graded assessment result |

The assessment grade and evidence are created atomically. Each assessment evidence row has a unique, protected link to its originating result. That result points to its attempt, tracked skill, and immutable version and includes the grader version. PostgreSQL checks the evidence track, value, and measurement date against the result and protects the row from updates. Passport shows the assessment title, scope, date, difficulty, method and recorded performance. An empty portfolio or skill shows **Not yet assessed** until eligible results exist.

Members can create dated self-reports. The evidence API determines the source from the operation, rejects client fields for source, owner and provenance, and provides no evidence update or delete endpoint. Administrators can inspect evidence records in a view-only listing. Demo data remains in its own browser-local workspace. Phase 4 evidence documents assessment performance within a defined internal scope. Comprehensive competency, qualification, accreditation and future retention require distinct claims and validation.
