# Skill management

The catalogue contains shared system skills and private skills visible to their owners. New accounts have an empty portfolio. Seeding adds catalogue entries only. Browser-local examples and their history stay in the demo features.

## Catalogue

Run `python backend/manage.py seed_skill_catalogue` from the repository root after migrating. The command inserts the starter set of 54 skills across nine categories. Running it again leaves existing records and administrator edits in place. Search accepts a skill name or description, category uses the slug, and source accepts `system` or `private`. Catalogue and portfolio collections support page-based pagination with a default of 20 and a maximum of 100.

Names are normalized with Unicode NFKC, whitespace collapsing, and case folding. The database enforces unique normalized names in the system catalogue and, independently, within each private owner's namespace. A system entry has no owner. The private owner comes from the session.

## Portfolio

Tracking a catalogue entry creates one user-to-skill relation. Creating a private skill also tracks it in the same transaction. An account can edit its custom title, description, and category, along with proficiency, priority, learning objective, and notes on any of its tracked skills. System catalogue changes go through platform admin.

Archive and restore are idempotent state changes. Archiving retains practice and evidence. Restoring reuses the existing tracked record, and attempts to track it again return an HTTP 409 conflict. Deactivating a catalogue skill or category removes it from catalogue browsing while existing tracking records keep their history.

The portfolio API combines real practice totals and recency with self-reported proficiency. The two values have independent meanings. See [API specification](API_SPECIFICATION.md) and [Competency evidence](COMPETENCY_EVIDENCE.md).
