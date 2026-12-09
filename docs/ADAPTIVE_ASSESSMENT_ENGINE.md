# Adaptive Assessment Engine

Phase 6.5 adds a rule-based assessment mode to StillSkilled. Standard assessments use their published fixed forms. Adaptive assessments assign one question at a time, grade each submitted response on the server and use response patterns, topic coverage and exposure to choose the next assignment.

## Taking an adaptive assessment

Track a supported catalogue skill, open Assessments and choose Adaptive Assessment. The starting difficulty can be automatic or selected explicitly. Refresh the workspace or resume from the catalogue or adaptive history. An answer becomes final when the server accepts it. The deadline starts when the attempt is created and continues while the page is closed. End early to save an incomplete summary.

The default target is eight submitted answers, with a hard cap of 12 questions and a 20-minute duration. The result shows the attempt status, delivered and answered counts, assigned and awarded marks, observed percentage, response outcomes, topic coverage, difficulty distribution and elapsed time. The percentage denominator includes every assigned question, including an unanswered final assignment. Review prompts reflect submitted answers. An unanswered topic can appear as missing coverage.

## Evidence and learning

An adaptive result records the type `adaptive`, provenance `server_graded_adaptive_assessment` and the frozen policy version. Standard assessment results, competency evidence, retention baselines and reassessment schedules retain their existing sources. Research readiness, longitudinal pairs, exports and predictive ML use the existing standard-result lineage. Adaptive attempts require neither research consent nor a model.

Learning recommendations may use qualified review observations from the latest completed adaptive attempt within 90 days. The `adaptive-topic-v1` integration applies the existing limited-evidence weight in `learning-v1` when the topic has no standard evidence. It can suggest a topic review and prioritize matching published resources or practice activities. Standard reassessment preferences remain available from the result page. Learning activity completion remains self-reported.

## Verification and operation

Run the additive migrations before seeding the catalogue. See [README](../README.md), the [selection policy](ADAPTIVE_SELECTION_POLICY.md), the [API specification](API_SPECIFICATION.md), the [security notes](ADAPTIVE_ASSESSMENT_SECURITY.md) and the [validation plan](ADAPTIVE_ASSESSMENT_VALIDATION_PLAN.md).

Observed scores describe one delivered sequence. Interpretation is affected by question difficulty, topic coverage, exposure, early stopping and the composition of the bank. Treat a review flag as a prompt for practice. Adaptive results carry no mastery classification, calibrated ability estimate or predictive score.
