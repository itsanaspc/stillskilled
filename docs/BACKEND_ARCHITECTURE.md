# Backend architecture

The backend is a Django 5.2 LTS project running on Python 3.12 with Django REST Framework, PostgreSQL 18 and Psycopg 3. The React frontend uses the versioned same-origin API through the Vite proxy during development and preview.

| Area | Responsibility |
| --- | --- |
| `backend/config` | Environment-based Django settings, URL registration, ASGI and WSGI entry points |
| `backend/accounts` | Custom email user, account admin, authentication and self-profile API, serializers, migrations and tests |
| `backend/core` | Liveness, safe CSRF error handling, account throttling, admin access policy and operational checks |
| `src/services/authApi.ts` | Same-origin JSON transport, error decoding and CSRF requests |
| `src/context/AuthContext.tsx` | Session restoration, profile state and cross-tab session change notification |
| `src/layouts/RequireAuth.tsx` | Workspace route authentication and return destination |
| `src/services/demoService.ts` | Versioned browser demo data, namespaced by account UUID |

## Backend module boundaries

| Future module | Intended ownership |
| --- | --- |
| Skills | Skill catalog and an individual's skill portfolio |
| Practice | Practice exercises, logs and provenance |
| Assessments | Question bank, scheduling, protected grading and evidence |
| Analytics | Read models and aggregation over scoped records |
| Organisations | Tenants, memberships, department structure and tenant-scoped roles |
| Notifications | Preferences, delivery and recovery/verification messages |
| Competency intelligence | Baselines, evaluation and inference with uncertainty |

Accounts own identity and self-profile details. Organisation permissions will come from membership in a particular organisation. Platform administration uses Django's account and permission infrastructure. Future domain modules should receive the authenticated actor and relevant scope explicitly. The liveness endpoint reports application process availability and makes no database query. Use `verify_database` to check PostgreSQL independently.

## Verification modes

Development settings target the configured PostgreSQL instance using the dedicated role. Django tests explicitly select `config.settings.test` and use SQLite in memory. Playwright starts a separate Django process and an isolated temporary SQLite file. This keeps automated tests away from the dedicated development data. PostgreSQL schema and migration checks run separately.
