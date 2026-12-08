# Backend architecture

The StillSkilled backend is a Django 5.2 LTS project running on Python 3.12 with Django REST Framework, PostgreSQL 18 and Psycopg 3. The React frontend uses the versioned same-origin API through the Vite proxy during development and preview. The admin presents the current product name while application labels and routes keep their existing contracts.

| Area | Responsibility |
| --- | --- |
| `backend/config` | Environment-based Django settings, URL registration, ASGI and WSGI entry points |
| `backend/accounts` | Custom email user, account admin, authentication and self-profile API, serializers, migrations and tests |
| `backend/core` | Liveness, safe CSRF error handling, account throttling, admin access policy and operational checks |
| `backend/skills` | Shared catalogue, private skills, scoped portfolios, and self-reported evidence |
| `backend/practice` | Scoped practice history, UTC aggregates, and dashboard read models |
| `backend/assessments` | Versioned authoring, publication snapshots, timed attempts, deterministic grading, schedules and result analytics |
| `backend/retention` | Evidence and recommendation rules, versioned configurations, read-only estimates, explicit daily snapshots and forecasts |
| `src/services/assessmentApi.ts` | Typed catalogue, attempts, results and schedule requests |
| `src/services/apiClient.ts` | Same-origin JSON transport, error decoding, and CSRF requests |
| `src/services/authApi.ts` and `src/services/workspaceApi.ts` | Account and workspace API contracts |
| `src/context/AuthContext.tsx` | Session restoration, profile state and cross-tab session change notification |
| `src/layouts/RequireAuth.tsx` | Workspace route authentication and return destination |
| `src/services/demoService.ts` | Versioned browser demo data, namespaced by account UUID |

## Backend module boundaries

| Future module | Intended ownership |
| --- | --- |
| Organisations | Tenants, memberships, department structure and tenant-scoped roles |
| Notifications | Preferences, delivery and recovery/verification messages |
| Model validation and inference | Longitudinal evaluation and reviewed inference with uncertainty |

Accounts own identity and profile details. Skill selectors enforce catalogue and portfolio visibility. Practice derives ownership through the portfolio and calculates aggregates on demand. Both modules reuse private responses, strict input validation, pagination, and timezone-aware fields. Management operations that add records to an active skill take a lock on its portfolio row so they serialize with archiving.

Organisation permissions will come from membership in a particular organisation. The liveness endpoint reports application process availability. Use `verify_database` to check PostgreSQL independently.

Assessment publication validates authoring data and freezes the participant content and rubric. The database workflow locks the tracked skill before the attempt when both are required. Grading dispatches through the saved grader version. Account-scoped selectors supply history, schedules and aggregates. PostgreSQL smoke verification covers row locking and provenance triggers separately from SQLite tests.

## Verification modes

Retention selectors load evidence, comparable result aggregates, practice and schedule context in fixed query batches. Live API calls derive the estimate without writes. The management command locks active tracked skill rows in ID order, skips existing daily captures and copies the inputs.

Development settings target the configured PostgreSQL instance using the dedicated role. Django tests explicitly select `config.settings.test` and use SQLite in memory. Playwright starts a separate Django process and an isolated temporary SQLite file. This keeps automated tests away from the dedicated development data. PostgreSQL schema and migration checks run separately.
