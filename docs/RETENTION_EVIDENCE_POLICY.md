# Retention evidence policy

StillSkilled keeps self-reported proficiency, practice activities, server-graded assessment performance, the estimated retention index and evidence quality distinct. A self-report or a practice log cannot establish a baseline. Practice duration, frequency and consistency can influence recommendations without changing the estimate or measured results.

The baseline is the latest eligible server-graded result with assessment evidence on the exact owned tracked skill. The evidence must match its completed result, and its measurement cannot be after the calculation time. Only results linked to a historically published assessment version qualify. A retired version remains valid for reproducing past results. At least 50% of that attempt's stored question responses must have recorded answers with the initial configuration. A qualifying answer can be incorrect. This rule excludes blank attempts and does not require a passing score. The score, version, scope, difficulty, original result, grading method, date and coverage remain separately visible.

Comparable attempts match the same tracked skill, published assessment version and grader method/version. A pinned version fixes skill scope, difficulty and rubric. Different assessment IDs, versions, difficulties or grading methods stay in separate comparison groups. A new qualifying version can establish its own baseline. The workspace flags possible repeat exposure when an earlier completed attempt used any of the same question-version IDs, including when a revised assessment reuses them. Reworded or copied questions with different IDs and exposure from other sources are outside this check.

| Evidence quality | Initial policy |
| --- | --- |
| Insufficient | No eligible baseline. Index, risk estimate and forecast are unavailable. |
| Limited | An eligible baseline exists and at least one stronger-evidence condition is unmet. |
| Stronger | The most recent eligible attempt has all its questions answered and at least 3 questions. There are at least 2 qualifying attempts in the last 90 days with at least 7 days between the earliest recent attempt and the baseline. |

These are product heuristics. Stronger evidence means better coverage and repeat timing under the same rule. It gives no calibrated probability or independent verification. A small question bank covers a narrow scope. Older results can still supply a baseline, with limited recency. After evidence removal, live calculations fall back to the next eligible result or become unknown. Saved snapshots preserve what their calculation used and flag a missing source.

The 50% coverage floor screens out mostly blank attempts while permitting an observed baseline from an incomplete attempt. For the stronger label, the 90-day window limits stale evidence and the 7-day span screens out same-session retries. These defaults are operational choices pending validation.
