# Question bank

Phase 6.1 augments the original bank with 46 forms and 92 original questions. The expansion has its own idempotent seed and structural validator. [Expanded assessment coverage](ASSESSMENT_EXPANSION.md) · [Validation](QUESTION_BANK_VALIDATION.md)

The starter catalogue is original and seeded with `python backend/manage.py seed_assessments` after `seed_skill_catalogue`. It has 11 assessments and 25 questions across Python, Linux, SQL, Networking, Git, JavaScript, cybersecurity fundamentals, incident response, Docker, and software engineering. Cybersecurity fundamentals uses the Security Governance catalogue skill. Software engineering uses Software Testing. Python includes two difficulty variants. Coverage includes introductory, intermediate, and advanced material.

Supported formats include single choice, multiple choice, true or false, and short answers. Code reading, debugging, troubleshooting, command interpretation, and practical scenarios use typed choice or exact-answer grading. Text snippets describe what to reason about. Submitted text is treated as data.

Platform administrators create draft assessment versions, draft question versions, options and assessment items in Django admin. Configure marks, display order, feedback, practice topics, and versioned rules. Use the preview action to review the participant payload before publishing. Publication validates the items and stores a complete snapshot. Retire a version to remove it from discovery. Publish a new numbered assessment version, and create new question versions when authored content changes. Review each new starter revision for accuracy, ambiguity, originality, accessibility, and fit to the skill metadata before release.
