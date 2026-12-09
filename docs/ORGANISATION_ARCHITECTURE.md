# Organisation architecture

Phase 7 adds tenant-scoped competency workspaces in the shared PostgreSQL database. A Django account retains its personal workspace and can hold a separate membership in each organisation. The API uses UUIDs for tenant routes and stable integer IDs for records within the route tenant.

## Request path

The React workspace switcher lists active memberships from the API. The UUID in the route selects the current organisation. The organisation screen remounts when the UUID changes and aborts scoped queries and mutations on unmount. Account sign-out unmounts the authenticated shell. React keeps private responses in current component memory.

Django loads the organisation through an active membership, then applies role and object-scope selectors. Every write transaction takes the relevant organisation row lock before reading current authority or mutating an existing workspace. Organisation creation writes the initial owner atomically. Ownership transfer updates the former and incoming owner in the same transaction. Active and archived records have explicit state and lifecycle rules.

## Data and read models

The `organisations` app contains API inputs, policy functions, transactional services, record representations and reporting selectors. Reporting evaluates live requirement versions and current evidence grants. It produces aggregate and row-level results from the same authorization scope. Reports have a 500-member and 500-requirement scope cap and a 10,000-row computation cap. Large scopes must use a team, member or requirement filter.

Assignments bind to a requirement version. Reviewed practice and resources use the existing learning catalogue. Graded completion is derived from an explicitly shared result for the exact assigned published form version, attempted after the assignment. Individual assessment and learning routes run through their existing authorization checks.

The two additive migrations add models, indexes and constraints, then install PostgreSQL triggers for selected cross-table tenant edges, immutable identity and requirement history, and the deferred active-owner invariant. The platform admin lists records read-only under Django admin permissions.

## Local verification and release

Apply the additive migrations with the normal Django database role. That role requires PostgreSQL schema creation and usage permissions for migrations and the optional isolated smoke check. Serve the frontend and API on the same origin in a deployment, keep session and CSRF cookie settings enabled, and retain private API cache headers through the reverse proxy. A hosted rollout is a separate activity.

From the repository root on PowerShell:

```powershell
conda activate skillexpiry
Push-Location backend
python manage.py check
python manage.py makemigrations --check --dry-run --settings=config.settings.test
python manage.py migrate --plan
python manage.py migrate
python manage.py test --settings=config.settings.test
python -m ruff check .
python -m ruff format --check .
Pop-Location
python -m pip check
python tests/postgres_organisation_smoke.py
npm.cmd run lint
node node_modules/typescript/bin/tsc --noEmit
npm.cmd run build
$env:SKILLEXPIRY_TEST_PYTHON = (Get-Command python).Source
$env:SKILLEXPIRY_TEST_BROWSER_CHANNEL = 'chrome'
$env:SKILLEXPIRY_TEST_PREVIEW = '0'
node tests/run.mjs
$env:SKILLEXPIRY_TEST_PREVIEW = '1'
node tests/run.mjs
```

The PostgreSQL script applies migrations to a uniquely named temporary schema on the configured local server, runs concurrent claims and isolation checks, and deletes that schema in a cleanup block. The Playwright runner uses an isolated SQLite database, loopback Django and either Vite development or production preview.

[Permission matrix](ORGANISATION_PERMISSIONS.md) · [Security boundaries](MULTI_TENANCY_SECURITY.md) · [API reference](API_SPECIFICATION.md)
