# Recommendation ranking

The code-versioned `learning-v1` policy multiplies normalized factors by the following weights.

| Factor | Weight | Trigger |
| --- | ---: | --- |
| Graded topic evidence | 26 | Recent incorrect or partial marks. A single answered question contributes 65% of the factor. A stale topic review contributes 25%. |
| Reassessment | 23 | An enabled schedule approaching within seven days gets 70%, or 100% if due. |
| Goal relevance | 16 | An explicit goal or skill objective contributes 60%. Matching topic or objective words, or an approaching target date, raises it to 100%. |
| Prerequisite | 12 | An edge for a goal contributes 50% for optional or 100% for required. |
| Practice recency | 8 | Last recorded practice over 14 days ago earns 100%. No recorded practice earns 50%. |
| Experimental retention | 6 | Moderate risk earns 50%. High or critical earns 100%. Unknown earns zero. |
| Format | 4 | The format is listed in preferences. |
| Difficulty | 3 | The difficulty matches the preference. |
| Duration | 2 | The activity fits the daily budget. Proximity within five minutes of preferred practice adds the full factor. |

Feedback adds or subtracts points as documented separately. Round the sum, clamp to 0–100 and sort by descending score, shorter duration and stable candidate key. Priority helps rank suggestions. It has no competency or probabilistic interpretation.

Matching uses shared case-folded words of at least three characters alongside exact topic, grade, format and skill metadata. Policy changes should use a new version. Assigned rows retain contributing factors, evidence identifiers, explanations and the policy version in their stored recommendation.

