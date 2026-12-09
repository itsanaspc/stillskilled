# Production readiness checklist

**Decision: conditionally ready for a controlled deployment.** Local application and PostgreSQL verification is separate from a hosting rollout.

## Before deployment

- Use `DJANGO_SETTINGS_MODULE=config.settings.production`. Inject the Django secret and database credentials through the platform. Set the actual explicit hostname and any exact HTTPS CSRF trusted origins.
- Terminate TLS at the approved ingress. Forward HTTPS information only from a proxy that strips and sets its own forwarding header. Set `DJANGO_TRUST_PROXY_HTTPS=true` only after that behavior is verified. Confirm secure cookies, CSRF and redirect behavior from a browser.
- Serve the Vite build and collected Django admin static files through a production server. Route API traffic through the same origin. Keep development, research, QA and secret files outside the document root. Deny oversized bodies at ingress, including chunked requests.
- Keep HSTS subdomain and preload options disabled until the target domain and its subdomains have been reviewed. Django reports the corresponding readiness warnings. Confirm the actual public frontend headers, admin access policy, error responses and log redaction.
- Confirm the PostgreSQL connection and TLS policy with the host. Run migrations after taking a verified backup. Keep `pg_dump --format=custom` backups and rehearse `pg_restore --exit-on-error` into an isolated database. Compare row counts and test access controls after restoration.
- Use `GET /api/v1/liveness/` for process liveness. Use a separate database check for readiness, and keep it private to the platform.
- Keep account email disabled until target TLS SMTP, sender identity, link origin, recovery and delivery are tested. Continue manual organisation identity checks.
- Keep Recalla in rule-based mode until the target provider consent, privacy, quota and free-tier conditions are validated. Review outbound egress and approved provider endpoints.
- Confirm backup restore, operational alert delivery, and security-event retention. Use role-specific smoke accounts and remove them after verification.

## Verification commands

From the repository root in PowerShell, with the `skillexpiry` environment active:

```powershell
python -m pip check
python backend/manage.py check --settings=config.settings.local
python backend/manage.py makemigrations --check --dry-run --settings=config.settings.test
python backend/manage.py migrate --check --settings=config.settings.local
Push-Location backend
python manage.py test --settings=config.settings.test
python -m ruff check . ../tests/security_secret_scan.py ../tests/organisation_query_count.py
python -m ruff format --check . ../tests/security_secret_scan.py ../tests/organisation_query_count.py
Pop-Location
python tests/postgres_organisation_smoke.py
python tests/organisation_query_count.py
npm.cmd run lint
node node_modules/typescript/bin/tsc --noEmit
npm.cmd run build
python tests/security_secret_scan.py
npm.cmd audit --json
python -m pip_audit --format json
$env:SKILLEXPIRY_TEST_PYTHON = (Get-Command python).Source
$env:SKILLEXPIRY_TEST_BROWSER_CHANNEL = 'chrome'
$env:SKILLEXPIRY_TEST_PREVIEW = '0'
node tests/run.mjs
$env:SKILLEXPIRY_TEST_PREVIEW = '1'
node tests/run.mjs
```

For a local production-like check, explicitly set `DJANGO_ALLOWED_HOSTS=stillskilled.invalid`, `DJANGO_CSRF_TRUSTED_ORIGINS=https://stillskilled.invalid`, `DJANGO_TRUST_PROXY_HTTPS=false` and `ACCOUNT_EMAIL_MODE=disabled` in a separate PowerShell session, then run `python backend/manage.py check --deploy --settings=config.settings.production`. Real deployment uses the actual host and ingress policy.
