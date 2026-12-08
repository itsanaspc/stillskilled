# Assessment security

- Session authentication and CSRF protect mutations. All member lookups use server-derived identity and scope the track, schedule, responses, result, and evidence to that account. Foreign IDs yield 404 where the object cannot be accessed.
- The catalogue exposes published metadata. An attempt exposes question text and option IDs with no correctness flags, accepted answers, rubric, or feedback. Post-completion feedback is visible to the owner. Client-supplied score, source, version, and actor fields are rejected.
- Server timestamps control expiry. PostgreSQL row locks serialize starts on a tracked skill and writes to the attempt. A transaction creates the result, evidence and schedule update together. A repeated submission returns the stored result. Unique constraints, immutable snapshot and provenance triggers, and database-backed throttles add enforcement.
- Platform staff with the appropriate Django permissions author bank content. Historical attempts, results, and evidence are read-only in admin. Only published content can enter a new attempt.

Browser-based assessment is appropriate for low-stakes internal use. Participants can consult external material or share question content and feedback. The platform does not claim controlled exam conditions or use webcam surveillance. Small banks also limit retake integrity. Set retention, appeal, correction, and access-review policies before higher-stakes use.
