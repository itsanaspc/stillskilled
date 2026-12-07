# Practice tracking

A practice session belongs to a tracked skill. The authenticated user must own that relationship. A record stores the event timestamp, duration, activity, optional notes, and optional difficulty and confidence ratings.

- Timestamps must use ISO 8601 with a timezone offset, and the server rejects future timestamps. The UI accepts a local date and time and sends the equivalent UTC timestamp.
- Duration is an integer from 1 to 480 minutes. Difficulty and confidence are optional integers from 1 to 5. The activity options are exercise, project work, review, course or workshop, and other.
- The history supports skill and inclusive UTC calendar-date filters. Editing can change the session details. The tracked skill association is immutable.
- Sessions can be edited or deleted after their skill is archived. Restore an archived skill to add a new session to it.

Dashboard totals use actual stored entries, including history for archived skills. The current week starts Monday at 00:00 UTC. Monthly values start on the first day of the current UTC month. Days since practice uses UTC calendar days. Weekly charts cover up to 12 calendar weeks. The Practice Centre applies its filters to both history and summary totals.

The backend derives duration, frequency, and last practice from rows at request time. Edits and deletions are reflected in the next read. Practice duration measures activity. It does not assign a proficiency level or assessment score.
