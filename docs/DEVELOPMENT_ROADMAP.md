# Development roadmap

## Phase 1 · Local frontend

Established the responsive React workspace, the fixture-driven skills portfolio, practice and assessment flows, analytics, passport and organisation preview.

## Phase 2 · Backend foundation and accounts

Introduces Django REST Framework, the dedicated PostgreSQL configuration, a custom email user, secure session authentication, self-profile editing and restricted platform administration. The frontend keeps local demo modules behind authentication and isolates their browser snapshots per account. The milestone includes API and browser tests, security decisions and run instructions.

## Phase 3 · Persistent skills, practice, and evidence

Adds the shared catalogue, private skills, tracked portfolio, practice history and aggregates, and self-reported evidence. New accounts start empty and simulated activity stays in explicitly labelled demo views.

## Phase 3.5 · StillSkilled identity

Updates the product name, logo, interface copy, metadata, and documentation. The existing database, account sessions, and local demo data retain their original technical identifiers.

## Phase 4 · Practical assessments and competency verification

Adds a versioned starter question bank, server-timed attempts, deterministic grading, scope-limited competency evidence, assessment history and configurable reassessment. Assessment validity, retention and correction workflows need further review before higher-stakes use.

## Phase 5 · Skill decay intelligence

Adds an uncalibrated exponential baseline with abstention, traceable evidence quality, illustrative risk bands, forecasts, explained recommendations, versioned configuration and explicitly captured history. Recorded practice, self-report, measured results and estimated retention remain distinct.

## Phase 6 · AI and machine learning

Collect consenting, comparable repeated assessment observations. Evaluate candidate models against score and time-gap baselines with chronological and user-disjoint holdouts, coverage reporting and bias checks. Generated questions require human review and versioned rubrics. Isolated practical execution requires a separate security design and review. [Validation plan](RETENTION_VALIDATION_PLAN.md)

Organisation support, notifications, calibrated predictions, payments and deployment belong to later milestones.
