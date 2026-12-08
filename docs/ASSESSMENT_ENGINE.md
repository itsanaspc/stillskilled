# Assessment engine

Phase 4 gives members with a tracked catalogue skill access to published assessments for that skill. The catalogue supports skill and difficulty filters. Assessments can be previewed before start with scope, duration, and passing threshold.

1. Start an attempt using an active tracked skill. The server creates it against a published assessment version, sets the deadline and returns participant-safe questions.
2. Save responses as you move through questions. Reloading the run restores saved responses and gets a fresh server time. Submit explicitly to grade the attempt. The server checks its own clock after obtaining the attempt lock.
3. Review the score, marks, pass outcome, question feedback, grading method, completion time, and practice topics. The result, assessment evidence, and updated schedule are written in one database transaction.
4. See completed results in history, Dashboard, Skill Detail, Passport, and Analytics. Set a 14-, 30-, 60-, or 90-day reassessment interval in Upcoming, or turn reassessment off. The default after the first completed attempt is 30 days. Changes anchor to the latest completion date, or to the current UTC date before any completion. Overdue dates remain eligible to view. Phase 5 displays retention context while preserving these preferences. [Retention engine](RETENTION_ENGINE.md)

An in-progress assessment can be resumed. A skill can have one open attempt at a time. An unpublished or retired version cannot be used to start an attempt. In-flight and historical attempts use their pinned snapshot even after publication of a new version. The results describe performance within the documented scope of a version. They carry no accreditation or independent professional verification.
