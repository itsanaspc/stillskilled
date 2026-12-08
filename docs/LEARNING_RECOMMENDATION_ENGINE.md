# Learning recommendation engine

Phase 6.4 adds operational personalization independent of research participation. The engine uses deterministic rules and works with zero approved predictive models. It never calls the prediction service. Any future model signal would require its own reviewed policy and would be restricted to the approved prediction context.

## Flow

1. Read the member's recent active tracked skills, preferences, explicit goals and existing workspace objectives.
2. Read up to three recent completed assessment results per skill. Group marks by the published snapshot's topic, with the legacy practice topic as a fallback. Each topic keeps the most recent retained observation from one form. The engine never pools scores from different forms.
3. Read recent practice recency, enabled reassessment dates, eligible experimental retention bands, catalogue prerequisites and the latest applicable feedback.
4. Rank eligible published assessments, topic reviews, exercises and editorially verified sources. A skill without curated activities can receive a generic, repeatable practice suggestion.
5. Return explanations with the recommendation. Explicit generation stores a copy with the assigned day and policy version.

Topic observations carry their assessment version, archived form metadata, date, difficulty, objectives, counts and marks. Any awarded marks between zero and that question's maximum indicate partial grading. A zero on answered questions can suggest a review. Unanswered questions lack observed performance. Observations at least 90 days old are stale. With one item the interface discloses limited coverage. Demonstration refers to the sampled questions and does not establish skill-wide mastery. Self-report, practice, assessment outcomes and experimental retention remain separate.

Retention risk uses the Phase 5 qualifying baseline and threshold helpers. It does not create retention snapshots or modify the retention configuration. Absence of a baseline contributes no risk points.

