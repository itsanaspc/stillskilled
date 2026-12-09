# Adaptive selection policy

## adaptive-v1

The release uses an experimental deterministic policy. The server freezes the eligible pool, question identities and versions, grading rules and option order, policy settings, required topics, initial difficulty decision and prior assignment counts at start. Bank publication or retirement affects new attempts.

| Decision | Rule |
| --- | --- |
| Eligibility | A system skill and category must be active. Its pool must contain at least as many published, locked, reviewed question identities as the configured question limit. The newest eligible version for each identity enters the pool. |
| Coverage | The four topics with the largest item count are required, with topic name as the tie-breaker. Each requires at least two eligible questions. The pool also needs at least two items in each difficulty. The release bank has one or more of every difficulty across each core topic. |
| Initial target | An explicit selection wins. Automatic mode uses the latest completed standard result on that skill from the past 180 days. A standard score under 50% starts at beginner, otherwise the standard form difficulty is reused. With no recent result the target is intermediate. |
| Difficulty changes | Two consecutive full-credit answers raise the target a tier and two consecutive zero-credit answers lower it. A move consumes the streak. A partial-credit answer clears it and an opposite outcome starts a new streak. Tiers are bounded by beginner and advanced. |
| Selection | Exclude assigned identities, then prefer an unanswered required topic. Rank remaining ties by smallest distance from target difficulty, fewest prior assignments for that tracked skill, least current coverage of the candidate topic and stable identity in ascending order. |
| Grading | Choices and short text use the fixed engine's deterministic validators and grader. In adaptive multiple-response items, a nonempty proper subset containing only correct choices earns half the points rounded down. A selection containing a distractor earns zero. |
| Completion | Stop once the minimum target and required coverage are satisfied. The hard cap and server deadline always apply. |
| Fallback | Within the coverage constraint, use the nearest available difficulty. If a required topic has no remaining eligible question, stop with insufficient coverage. An exhausted pool with coverage but below the target yields an incomplete result. |

The policy uses difficulty to route questions. Self-reported proficiency, the retention index and ML predictions are outside the routing inputs. Remaining time is enforced as a hard deadline. The release has no per-question timing estimates. With healthy prequalified pools, four required topics fit within eight answers and normal attempts stop at eight.

Configure `ADAPTIVE_ASSESSMENT_LIMITS` as a Django settings mapping with `minimum`, `maximum` or `duration_minutes` overrides. Limits must satisfy 4 ≤ minimum ≤ maximum ≤ 40, with duration from 1 to 120 minutes. An increase in the maximum may make a small subject pool unavailable. Existing attempts use their frozen limits. Keep released rules available for in-flight and historical attempts when changing the policy identifier.
