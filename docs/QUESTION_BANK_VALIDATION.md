# Question bank structural validation

From the repository root, activate the existing Conda environment and run:

```powershell
python backend/manage.py seed_skill_catalogue
python backend/manage.py seed_assessments
python backend/manage.py seed_expanded_assessments
python backend/manage.py validate_question_bank
```

The expansion validates the authored source before inserting and publishing its draft forms. The validation command also inspects published and retired database versions. It checks unique and normalized identities, duplicate prompts across distinct question identities, the 15-by-3 coverage matrix, valid skill mapping and difficulty, required objectives and explanations, marks, ordered membership, distinct choices, valid correct-option positions, accepted answer rules, and frozen snapshot consistency. Conflicts fail the command with a nonzero exit status. The original bank retains its historical metadata shape.

These checks establish that the content can be presented and graded deterministically. They do not validate the topic difficulty, distractor quality, job relevance, fairness or form equivalence. Expert review is pending across the bank. Prioritize Linux atomic replacement and process behavior, CSS layer precedence, PostgreSQL recovery expectations, platform-specific GitHub review settings, and the depth of the advanced question set. Pilot form timing and short-answer variants with real participants before using the bank for consequential decisions. The CSS and PostgreSQL questions were checked against technical references. [CSS cascade layers](https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_cascade/Cascade) · [PostgreSQL continuous archiving](https://www.postgresql.org/docs/current/continuous-archiving.html)
