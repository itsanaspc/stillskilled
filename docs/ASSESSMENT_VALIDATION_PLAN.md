# Assessment validation plan

Phase 6.1 adds automated source and snapshot checks and two proposed parallel forms for Python beginners. The checks establish grading structure and coverage. Independent review and data on difficulty, item performance and form equivalence remain open. [Bank validation](QUESTION_BANK_VALIDATION.md)

1. Have subject-matter reviewers independently solve draft questions and verify the tracked skill, learning objective, difficulty, accepted answer, marks and explanation.
2. Exercise edge cases with reproducible fixtures for every rubric, including invalid options, whitespace, case, multiple selections, empty answers, threshold boundaries, and history after a version change.
3. Verify rejection of cross-account IDs, missing CSRF tokens, expired writes, arbitrary score fields, and direct assessment evidence creation. Verify concurrent submissions on PostgreSQL and atomic rollback on failure.
4. Pilot each version with consenting participants. Track completion, question-level response patterns, accessibility issues, difficulty and disputed answers. Publish corrected drafts as new versions and keep historical results linked to the original version.
5. Before claiming measured retention, gather sufficiently spaced repeat results, compare bank versions, account for retake familiarity, and validate performance against independent practical criteria. Thresholds and the starter content are author-selected. They require empirical validation before use in consequential decisions.
