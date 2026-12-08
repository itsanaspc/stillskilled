# Grading engine

`backend/assessments/grading.py` contains the deterministic grading registry. Each published snapshot captures its grader version, question text, options, marks, explanations, and configuration. Changes to grading behavior require a new registry entry so old versions remain reproducible.

- Single choice and true/false require the exact option ID. Multiple choice compares a distinct, unordered set of option IDs. Choices award full or zero marks.
- Short answers compare the entire answer to explicitly accepted values using Unicode NFKC, collapsed whitespace, and the rubric's case policy. Free text without an objective accepted answer needs a future manual-review workflow.
- Blank responses receive zero marks. Percentage is rounded to two decimals for display. Pass uses exact marks against the configured threshold before rounding. The linked evidence value is the percentage rounded to an integer.
- The stored grade contains the awarded and maximum marks, completion date, pass outcome, method, and version. Feedback comes from the published question material after completion.

Future practical execution needs a distinct grading adapter and a reviewed, isolated job runner. Define signed execution requests, least privilege, network and resource limits, deterministic test fixtures, audit requirements, and explicit failure semantics before offering code execution. Phase 4 executes no submitted code.
