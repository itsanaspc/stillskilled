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

## Phase 6.1 · Assessment coverage and research data

Expands authored assessments across 15 subjects, tracks assigned-question overlap, and adds research opt-in, reproducible eligibility rules, aggregate readiness and explicit pseudonymized exports. Expert review and empirical assessment validation remain open. [Assessment expansion](ASSESSMENT_EXPANSION.md) · [Data foundation](ML_DATA_FOUNDATION.md)

## Phase 6.2 · Secure ML dataset preparation

Adds source validation against current consent, a feature registry, exact cutoff and window checks, evaluation partitions, aggregate diagnostics, and reproducible prepared datasets. Empty sources block training. No model fitting is part of this milestone. [Pipeline architecture](ML_PIPELINE_ARCHITECTURE.md)

## Phase 6.3 · Experiment framework

Adds the gated baseline and candidate runner, validation-only selection, one-time holdout confirmation per protocol, signed numeric model artifacts and explicit approval. The live cohort remains blocked and Phase 5 retention continues unchanged. [Experiment engine](ML_EXPERIMENT_ENGINE.md)

## Phase 6.4 personalized learning

Phase 6.4 adds curated learning content, topic evidence, deterministic ranking, configurable daily and weekly plans, progress and private feedback. Phase 6.4.1 refines the Learning Plan workspace. [Recommendation validation plan](RECOMMENDATION_VALIDATION_PLAN.md)

## Phase 6.5 · Adaptive assessments

Adds a separate, rule-based adaptive assessment mode and 120 questions across eight subjects. The release uses frozen, versioned question pools, server-controlled sessions and account-scoped results. Qualified topic observations can guide practice within the existing learning policy. [Adaptive assessment engine](ADAPTIVE_ASSESSMENT_ENGINE.md)

## Phase 6.6 · Recalla AI

Adds an account-scoped learning assistant with Django-hosted Gemini and Groq adapters, optional offline Ollama, rule-based guidance, provider-specific privacy controls, persistent conversations and formal assessment safeguards. Public cloud verification belongs to the hosted release. [Recalla architecture](RECALLA_AI_ARCHITECTURE.md)

## Phase 6.6.1 · Floating Recalla workspace

Recalla opens from an authenticated workspace launcher and contextual links. The floating panel and dedicated workspace share conversation and draft state. Formal assessment activity hides the floating launcher and panel. [Recalla user guide](RECALLA_USER_GUIDE.md)

## Phase 7 · Organisation and workforce competency

Adds tenant-scoped workspaces, identity-confirmed invitation claims, teams, job profiles, versioned requirements, explicit evidence sharing, learning assignments and authorized analytics and CSV reports. Recalla continues to use personal context. [Organisation architecture](ORGANISATION_ARCHITECTURE.md)

## Phase 8 recommendation

Prioritize a consented pilot with a small number of organisations. Add verified email ownership and test invitation recovery, identity and permission workflows, accessibility and report interpretation before considering deployment or wider use.

## Ongoing assessment validation

Prioritize independent item review, accessibility and comprehension testing, and an opt-in low-stakes pilot focused on coverage, timing, repeated exposure and the usefulness of topic recommendations. Use documented acceptance criteria before considering psychometric calibration or standard-form comparability. [Adaptive validation plan](ADAPTIVE_ASSESSMENT_VALIDATION_PLAN.md)

Collect consented comparable repeats and independently reviewed parallel forms as separate ongoing research. Review future reports by protocol and define monitoring for supported cohorts, drift and recalibration. [Evaluation strategy](ML_EVALUATION_STRATEGY.md)

Notifications, calibrated predictions, payments and deployment belong to later milestones.

## Phase 8 · Security, performance and production readiness

Adds opt-in account email, production settings, private-artifact and API body controls, and a fixed-query team list. Deployment prerequisites and residual risks are tracked in the [production readiness checklist](PRODUCTION_READINESS_CHECKLIST.md).
