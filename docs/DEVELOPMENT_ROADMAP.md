# Development roadmap

## Phase 1 · Local frontend

Established the responsive React workspace, the fixture-driven skills portfolio, practice and assessment flows, analytics, passport and organisation preview.

## Phase 2 · Backend foundation and accounts

Introduces Django REST Framework, the dedicated PostgreSQL configuration, a custom email user, secure session authentication, self-profile editing and restricted platform administration. The frontend keeps local demo modules behind authentication and isolates their browser snapshots per account. The milestone includes API and browser tests, security decisions and run instructions.

## Phase 3 · Persistent skills, practice, and evidence

Adds the shared catalogue, private skills, tracked portfolio, practice history and aggregates, and self-reported evidence. New accounts start empty and simulated activity stays in explicitly labelled demo views.

## Phase 3.5 · StillSkilled identity

Updates the product name, logo, interface copy, metadata, and documentation. The existing database, account sessions, and local demo data retain their original technical identifiers.

## Recommended Phase 4 · Server-graded assessments

1. Establish a versioned question bank and assessment-attempt model with explicit ownership and scoring rules.
2. Score attempts on the server and create assessment evidence linked to the attempt and rubric version.
3. Build account-safe assessment history and tested provenance and correction workflows.
4. Define retention, export, and deletion rules before collecting wider competency evidence.

Organisation support, notifications, predictive analytics, payments and deployment belong to later milestones.
