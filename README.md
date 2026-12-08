# StillSkilled

**You learned it. Can you still do it?**

**StillSkilled – Intelligent Skill Retention and Competency Management Platform**

Track professional skills, log your practice, and document self-reported proficiency and competency evidence. Django sessions protect the PostgreSQL-backed workspace. Sample assessments, simulated analytics, sample certifications, and the organisation preview use separate demo data.

Phase 3.5 introduces the StillSkilled identity. Use the existing database, role, Conda environment, and backend environment file when starting the renamed application.

## Set up on Windows 11

Use Node.js 22 (22.13 or later), the existing `skillexpiry` Conda environment with Python 3.12 and the running PostgreSQL 18 service. Run the setup commands from the repository root in PowerShell.

```powershell
conda activate skillexpiry
python --version
python -m pip install -r backend/requirements-dev.txt
npm.cmd ci
```

If PowerShell does not have the Conda command, use the Conda Prompt or invoke the existing environment's `python.exe` directly.

If the backend environment file does not exist, create it once with a random key.

```powershell
if (-not (Test-Path -LiteralPath 'backend/.env')) {
    $projectSecret = python -c "import secrets; print(secrets.token_urlsafe(64))"
    $projectEnv = (Get-Content -Raw -LiteralPath 'backend/.env.example').Replace(
        'DJANGO_SECRET_KEY=', ('DJANGO_SECRET_KEY=' + $projectSecret)
    )
    [IO.File]::WriteAllText((Join-Path (Get-Location).Path 'backend/.env'), $projectEnv)
    Remove-Variable projectSecret, projectEnv
}
code backend/.env
git check-ignore backend/.env
```

Enter the dedicated PostgreSQL password on the `DB_PASSWORD=` line in VS Code and save privately. If the value contains spaces or comment characters, quote it using dotenv syntax. The example uses `skillexpiry_db`, `skillexpiry_user`, `localhost` and `5432`. Keep `DJANGO_DEBUG=true` for loopback HTTP. Keep the existing database and role permissions.

## Verify and run

Run Django from the repository root with Conda active. The existing Phase 3 installation can start directly after the database check.

```powershell
python backend/manage.py verify_database --require-schema
python backend/manage.py runserver 127.0.0.1:8000
```

For a fresh installation, run `python backend/manage.py migrate` and `python backend/manage.py seed_skill_catalogue` before verifying the schema and starting Django.

In another terminal, start the frontend.

```powershell
npm.cmd run dev
```

Open **http://localhost:5173**, create an account, and open **My Skills** to add a catalogue or private skill. Every new portfolio starts empty. Vite proxies `/api/` to Django on port 8000. Optional platform administration runs on **http://127.0.0.1:8000/admin/**. To authorize a platform administrator locally, run `python backend/manage.py createsuperuser` and enter details interactively. This creates a Django account and leaves PostgreSQL privileges unchanged.

## Checks

```powershell
python -m ruff check backend
python -m ruff format --check backend
python backend/manage.py check
python backend/manage.py makemigrations --check --dry-run
Push-Location backend
python manage.py test --settings=config.settings.test
Pop-Location
npm.cmd run lint
npm.cmd run build
npx.cmd playwright install chromium
npm.cmd test
```

The Django and browser test suites select isolated SQLite settings explicitly. The browser test runner manages loopback servers on ports 8090 and 5190, with a scratch SQLite file under `.qa/`. Set `SKILLEXPIRY_TEST_PYTHON` to the full Conda Python path if needed, or activate the Conda environment first. To use an installed Chrome, set `$env:SKILLEXPIRY_TEST_BROWSER_CHANNEL = 'chrome'` before `npm.cmd test`. Run the browser suite against a built frontend by setting `$env:SKILLEXPIRY_TEST_PREVIEW = '1'` after the build.

Skills and practice persist across browser sessions for the same account. **Dashboard** and **Analytics** report actual practice activity. The **Competency Passport** shows recorded evidence, and demonstrated competency is unavailable until assessment evidence exists. The local demo reset applies to browser examples and leaves database records intact. Password recovery and email verification are unavailable in this milestone.

## Documentation

- [Brand guidelines](docs/BRAND_GUIDELINES.md)
- [Phase 3.5 rebranding report](docs/REBRANDING_REPORT.md)

- [Project overview](docs/PROJECT_OVERVIEW.md)
- [Phase 1 frontend audit](docs/FRONTEND_AUDIT.md)
- [Frontend architecture](docs/FRONTEND_ARCHITECTURE.md)
- [Backend architecture](docs/BACKEND_ARCHITECTURE.md)
- [Database schema](docs/DATABASE_SCHEMA.md)
- [API specification](docs/API_SPECIFICATION.md)
- [Authentication flow](docs/AUTHENTICATION_FLOW.md)
- [Skill management](docs/SKILL_MANAGEMENT.md)
- [Practice tracking](docs/PRACTICE_TRACKING.md)
- [Competency evidence](docs/COMPETENCY_EVIDENCE.md)
- [Security plan](docs/SECURITY_PLAN.md)
- [Development roadmap](docs/DEVELOPMENT_ROADMAP.md)
- [AI strategy](docs/AI_STRATEGY.md)
