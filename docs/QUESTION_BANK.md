# Question bank

Phase 6.1 augments the original bank with 46 forms and 92 original questions. The expansion has its own idempotent seed and structural validator. [Expanded assessment coverage](ASSESSMENT_EXPANSION.md) · [Validation](QUESTION_BANK_VALIDATION.md)

The starter catalogue is original and seeded with `python backend/manage.py seed_assessments` after `seed_skill_catalogue`. It has 11 assessments and 25 questions across Python, Linux, SQL, Networking, Git, JavaScript, cybersecurity fundamentals, incident response, Docker, and software engineering. Cybersecurity fundamentals uses the Security Governance catalogue skill. Software engineering uses Software Testing. Python includes two difficulty variants. Coverage includes introductory, intermediate, and advanced material.

Supported formats include single choice, multiple choice, true or false, and short answers. Code reading, debugging, troubleshooting, command interpretation, and practical scenarios use typed choice or exact-answer grading. Text snippets describe what to reason about. Submitted text is treated as data.

Platform administrators create draft assessment versions, draft question versions, options and assessment items in Django admin. Configure marks, display order, feedback, practice topics, and versioned rules. Use the preview action to review the participant payload before publishing. Publication validates the items and stores a complete snapshot. Retire a version to remove it from discovery. Publish a new numbered assessment version, and create new question versions when authored content changes. Review each new starter revision for accuracy, ambiguity, originality, accessibility, and fit to the skill metadata before release.


## Phase 6.5 adaptive coverage

The adaptive release adds 120 original questions to the 117 standard prompts, for 237 question identities. The standard catalogue retains its 57 forms across 15 subjects. Each adaptive subject has 15 eligible questions, with five at each of the three difficulty levels and coverage of these four topics.

| Adaptive subject | Tracked skill | Topics |
| --- | --- | --- |
| Python | Python | Control flow, Exceptions, Functions, Sequences |
| JavaScript | JavaScript | Arrays, Closures, Modules, Promises |
| SQL | SQL | Aggregates, Joins, SELECT, Transactions |
| Linux | Linux | File metadata, Permission changes, Permissions, Processes |
| Computer Networking | Networking | DNS, HTTP, Subnetting, Transport protocols |
| Cybersecurity Fundamentals | Security Governance | Control ownership, MFA, Passwords, Risk management |
| Git and GitHub | Git | Branching, Remotes, Revert, Working tree |
| Web Application Security | Threat Modelling | Access control, Output handling, Request integrity, Security logging |

`backend/assessments/bank/phase65.txt` holds the authored source. The seeder checks stable identities, normalized prompt uniqueness across the existing bank, the deterministic grading schema, metadata and coverage. Published version 1 rows are idempotent and carry the `author_checked` review state. Independent review and calibration are future work. Run `python backend/manage.py seed_adaptive_assessments --check` to audit the seeded catalogue and report current availability.
