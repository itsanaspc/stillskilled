# Recommendation validation plan

Run the full isolated Django and Playwright suites, then run `python tests/postgres_learning_smoke.py` on a migrated and seeded development database. The smoke test creates temporary accounts without research consent, exercises the real PostgreSQL time-budget and duplicate guards, commits concurrent operations to confirm persistence, and removes the synthetic accounts. The graded smoke observation is rolled back. Existing assessment, retention, research and ML tests remain regression coverage.

Editorial reviews should check the resource URL and learning objective separately. Have a reviewer compare topic labels, assessment coverage, content relevance, difficulty and reading time. Review sparse evidence, missing practice and withdrawn research consent independently. For usability, observe plan discovery, activity selection, time-budget interpretation and feedback at mobile and desktop viewports.

Future testing can measure explanation comprehension, time fit, voluntary helpfulness and opt-out frequency. Compare versions on enough observations to answer a declared question. Learning effectiveness or prediction validity requires separate evaluation with appropriate consent, outcomes, grouping and bias controls. No effectiveness or predictive accuracy is claimed for this phase.

