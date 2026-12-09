# StillSkilled v1.0 deployment guide

**Target** · a controlled demo at one Render HTTPS origin. Render builds the Dockerfile from the private GitHub branch. One Gunicorn worker with three threads runs Django, WhiteNoise serves compiled React and admin assets, and Neon stores PostgreSQL data. A fresh deployment has closed registration, disabled email and deterministic Recalla guidance.

## 1. Create Neon and initialize it

1. In the Neon Console create a **Free** project for the demo. Select a region close to the intended Render service and create or select a **fresh** database. Keep local backups and accounts out of this database.
2. Open **Connect** and copy two connection strings for the same database and role. Keep the direct URL in the operator session. Save the pooled URL, whose hostname contains `-pooler`, as the Render secret. The client enforces certificate and hostname verification with the system CA store and preserves the requested channel binding. [Neon connection pooling](https://neon.com/docs/connect/connection-pooling)
3. Use a local PowerShell terminal with the `skillexpiry` Conda environment. Enter the direct URL at the masked prompt. Review its database and hostname in Neon before running initialization.

```powershell
conda activate skillexpiry
python -m pip install -r backend/requirements-production.txt
$env:DJANGO_SETTINGS_MODULE = 'config.settings.production'
$env:DJANGO_ALLOWED_HOSTS = 'your-service.onrender.com'
$env:ACCOUNT_EMAIL_MODE = 'disabled'
$env:DATABASE_URL = [Net.NetworkCredential]::new('', (Read-Host 'Neon direct URL' -AsSecureString)).Password
$env:DJANGO_SECRET_KEY = [Net.NetworkCredential]::new('', (Read-Host 'Django secret from your password manager' -AsSecureString)).Password
python backend/manage.py prepare_release --initialize
python backend/manage.py prepare_release --check-only
python backend/manage.py createsuperuser --email operator@example.invalid
Remove-Item Env:DATABASE_URL, Env:DJANGO_SECRET_KEY
```

Generate a deployment secret privately with a password manager or Python's `secrets.token_urlsafe(64)`. Use the same secret in Render and keep it out of terminal history, Git and logs. Replace the operator email before executing the command. Django prompts for the admin password interactively. Provision any ordinary test accounts through Django admin for named testers. There is no web bootstrap endpoint or default credential.

`prepare_release --initialize` takes a direct PostgreSQL advisory lock, applies migrations, seeds the skill, standard, expanded, adaptive and learning catalogues, then verifies migrations, required guards and minimum catalogue counts. It is safely rerunnable. Only initial setup, catalogue updates and new migrations need this command. The deployed process runs the read-only check at startup, with bounded retries for connection errors. Render's steady-state health probe performs no database query. Render Free spins down after about 15 minutes idle, has an ephemeral filesystem and blocks common outbound SMTP ports. Neon Free can scale compute to zero. Check both dashboards for current allowances and expect cold-start latency. [Render Free limits](https://render.com/docs/free) · [Neon Free plan](https://neon.com/blog/how-to-make-the-most-of-neons-free-plan)

## 2. Connect the private branch and create the service

1. Review `git status --short`, run the release checks, and review GitHub access. After publication authorization, commit the intended files and run `git push -u origin phase-9-deployment-release`. Keep the repository private.
2. In Render choose **New → Web Service → Git Provider** and connect the private `itsanaspc/stillskilled` repository. Select **phase-9-deployment-release**.
3. Use **Free**, the region near Neon, **Docker** runtime, repository root as root directory, `./Dockerfile` as Dockerfile path, and `.` as build context. Leave the Docker command override blank. Disable Auto-Deploy for the initial handoff. Enter `/api/v1/liveness/` as the health check path. Render supplies HTTPS, `PORT` and the public hostname. [Render web service setup](https://render.com/docs/web-services)
4. Set the following values in Render's **Environment** section. Use its exact generated hostname and full HTTPS origin. Enable Django proxy HTTPS handling only for Render's TLS-terminating ingress and verify the result with real requests. The Dockerfile collects static files at build time with a database-free profile.
5. Trigger **Manual Deploy → Deploy latest commit**. Watch the build and startup checks. A deployment that reports missing migrations or an incomplete catalogue needs the direct operator command above.

### Environment variables

| Variable | Value or source |
| --- | --- |
| `DJANGO_SETTINGS_MODULE` | `config.settings.production` (image default) |
| `DJANGO_SECRET_KEY` | Required. Random secret, at least 50 characters. Keep private. |
| `DJANGO_ALLOWED_HOSTS` | Required. Exact Render hostname, for example `your-service.onrender.com`. Comma-separate additional explicit names if needed. |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://your-service.onrender.com`. Any additional origin must match an allowed hostname. |
| `DJANGO_TRUST_PROXY_HTTPS` | `true` behind Render's trusted ingress. Defaults to false. |
| `PORT` | Render-provided, default 10000 in the startup script. |
| `FRONTEND_DIST` | Optional artifact path override. Default `/app/dist-release` in the image. |
| `DATABASE_URL` | Required unless using the split fields. Pooled Neon URL in Render, direct URL in the operator terminal. Do not put it in shell arguments, Git or logs. |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST` | Required only when `DATABASE_URL` is absent. Use the corresponding PostgreSQL values. |
| `DB_PORT`, `DB_SSLMODE`, `DB_CHANNEL_BINDING` | Optional split settings. Defaults 5432, `verify-full`, `prefer`. The effective TLS mode remains `verify-full` even with Neon's `sslmode=require` URL. |
| `ACCOUNT_EMAIL_MODE` | `disabled`. The controlled release blocks other values. |
| `RECALLA_ENABLED`, `RECALLA_MODE`, `RECALLA_EXTERNAL_ALLOWED` | Start with `true`, `rules`, `false`. For an eligible pilot use `true`, `cloud`, `true`. |
| `RECALLA_PRIMARY_PROVIDER`, `RECALLA_SECONDARY_PROVIDER` | `gemini`, blank. |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | The key comes from your eligible Free project in Google AI Studio. Keep blank until verified. Model `gemini-3.5-flash-lite`. |
| `GROQ_API_KEY`, `GROQ_MODEL` | Blank for this release. |
| `OLLAMA_ENABLED`, `OLLAMA_BASE_URL`, `OLLAMA_MODEL` | `false`; leave the URL and model unset. |
| `RECALLA_TIMEOUT_SECONDS`, `RECALLA_MAX_INPUT_CHARS`, `RECALLA_MAX_OUTPUT_TOKENS` | Suggested 20, 1600, 500. |
| `RECALLA_HISTORY_TURNS`, `RECALLA_CONTEXT_CHARS` | Suggested 2, 3000. |
| `RECALLA_USER_PER_MINUTE`, `RECALLA_USER_PER_DAY`, `RECALLA_GLOBAL_PER_DAY`, `RECALLA_CONCURRENT_REQUESTS` | Suggested 2, 5, 15, 1. Reduce these if the project allowance is lower. |

The image forces `DEBUG=False`, secure session and CSRF cookies, HTTPS redirects and closed registration. HSTS subdomain coverage and preload remain disabled for the provider-owned hostname. [Safe environment example](../deploy/production.env.example)

## 3. Verify the hosted release

- Open the HTTPS URL. Check one HTTP-to-HTTPS redirect without a loop. Verify that the landing page and built JS load, that login works, and that CSRF cookies and session cookies have Secure and HttpOnly attributes.
- Directly open and refresh `/settings`, an authorised organisation route, and `/recalla`. Check signed-out redirect and post-login return. Check an unknown API route and a missing static file return 404, and `/admin/` uses Django's admin sign-in. Check public registration produces the closed-registration response.
- Create an explicitly disposable tracked skill or practice record. Restart the service from Render and verify the record remains. Remove the disposable record afterward.
- Review the current model quota, allowed regions, age policy and Free plan in Google AI Studio. Google lists Free standard model input/output for `gemini-3.5-flash-lite`. Free-tier submitted content and responses can be used to improve products. Keep cloud disabled for audiences or regions whose terms require paid service, including users in the EEA, Switzerland and the UK under the terms reviewed for this handoff. [Gemini pricing](https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite) · [Gemini terms](https://aistudio.google.com/docs/terms)
- Only after confirming the project and use case qualify, set `RECALLA_MODE=cloud`, `RECALLA_EXTERNAL_ALLOWED=true` and the server-side key. Redeploy, authorize Gemini inside Recalla, turn Personal context off, and send one nonsensitive test prompt. Record the actual **Cloud AI** or **Rule-based guidance** label. On quota or provider failure, keep rule-based mode while investigating.
- Before broad sharing, verify the private backup procedure and review Render logs and usage, Neon storage/compute, and Google AI Studio rate and billing status. Keep traffic controlled. Do not create synthetic keep-alive traffic.

## 4. Backup, restore, maintenance and rollback

For cloud backups use PostgreSQL client tools compatible with the Neon server, the direct endpoint, verified TLS, and the interactive password prompt. Keep archives outside the repository.

```powershell
$env:PGSSLMODE = 'verify-full'
$env:PGSSLROOTCERT = 'system'
pg_dump --host '<neon-direct-host>' --username '<role>' --dbname '<demo-db>' --password --format=custom --no-owner --no-privileges --file '<private-path>/stillskilled.dump'
pg_restore --host '<separate-restore-host>' --username '<restore-role>' --dbname '<fresh-restore-db>' --password --exit-on-error --single-transaction --no-owner --no-privileges '<private-path>/stillskilled.dump'
```

Check the restore target before running the command. Restore production archives only into an isolated, access-controlled target. Verify migration history, constraints and representative record counts, then remove the temporary database. Never restore a private local archive into the public demo.

From the direct operator session, run `python backend/manage.py refresh_retention --dry-run` before running `refresh_retention`; run `prune_auth_windows` and `clearsessions` as needed. For a failed deployment, roll back to a known-good image in Render after confirming schema compatibility. Solve database changes with an additive correction or a separately verified restore before pointing a service at it. [Render Free limits](https://render.com/docs/free)

## 5. Publish after authorization

After hosted verification and explicit approval, update the demo link and publish the `v1.0.0` release from the verified commit with the prepared notes. Do not publish secrets, database archives, private QA logs or research data. [Release checklist](RELEASE_CHECKLIST.md) · [Release notes](RELEASE_NOTES_v1.0.0.md)

## Local verification commands

Run from the repository root in the `skillexpiry` environment.

```powershell
python -m pip install -r backend/requirements-dev.txt
npm.cmd ci
npm.cmd run lint
node node_modules/typescript/bin/tsc --noEmit
npm.cmd run build
npm.cmd run build:release
python -m ruff check backend tests/security_secret_scan.py
python -m ruff format --check backend tests/security_secret_scan.py
python backend/manage.py test --settings=config.settings.test
python backend/manage.py check --settings=config.settings.local
python backend/manage.py makemigrations --check --dry-run --settings=config.settings.test
python backend/manage.py migrate --check --settings=config.settings.local
python tests/security_secret_scan.py
$env:SKILLEXPIRY_TEST_PYTHON = (Get-Command python).Source
$env:SKILLEXPIRY_TEST_BROWSER_CHANNEL = 'chrome'
$env:SKILLEXPIRY_TEST_PREVIEW = '0'
npm.cmd test
$env:SKILLEXPIRY_TEST_PREVIEW = '1'
npm.cmd test
```

For a production settings check in a separate terminal, set a throwaway `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS=stillskilled.invalid`, `DJANGO_CSRF_TRUSTED_ORIGINS=https://stillskilled.invalid`, and a placeholder TLS PostgreSQL URL. Then run `python backend/manage.py check --deploy --settings=config.settings.production`. Django reports the two deliberate HSTS policy warnings. This command performs no database initialization.
