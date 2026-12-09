<div align="center">
  <img src="src/assets/mark.svg" alt="" width="56" height="56">
  <h1>StillSkilled</h1>
  <p><strong>You learned it. Can you still do it?</strong></p>
  <p>A skill retention and competency management platform for individuals and teams.</p>
</div>

<p align="center">
  <img alt="v1.0.0 release candidate" src="https://img.shields.io/badge/v1.0.0-release_candidate-285933">
  <img alt="Cloud deployment pending" src="https://img.shields.io/badge/cloud-deployment_pending-8A5D25">
  <img alt="React and TypeScript" src="https://img.shields.io/badge/frontend-React_%2B_TypeScript-3178C6">
  <img alt="Django REST Framework" src="https://img.shields.io/badge/API-Django_REST_Framework-285933">
  <img alt="PostgreSQL" src="https://img.shields.io/badge/database-PostgreSQL-4169E1">
</p>

<p align="center">
  <a href="#features">Features</a> ·
  <a href="#screenshots">Screenshots</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#run-locally">Run locally</a> ·
  <a href="#verification">Verification</a>
</p>

## Why StillSkilled

A completed course records what someone learned at a point in time. Months later, an individual may struggle to decide which skills to revisit, and a team lead may have little recent evidence against a role’s requirements.

StillSkilled gives **individual learners and professionals** a way to track skills, practise, measure performance and choose what to review. **Training leads and team managers** can define versioned competency requirements and review the assessment evidence that members explicitly share.

## Features

| Area | What’s implemented |
| --- | --- |
| **Personal skills and practice** | Catalogue and private skills, practice logs, self-reported proficiency, progress analytics and a Competency Passport. |
| **Standard and adaptive assessments** | Timed and server-graded standard assessments, rule-based adaptive question selection, versioned question banks, score history and reassessment scheduling. |
| **Competency evidence** | Dated observations with source and assessment version. Reports separate observed scores from self-reports and distinguish missing, outdated and insufficient evidence. |
| **Experimental skill retention** | Rule-based estimates and review priorities derived from eligible assessment evidence and practice history. Estimates are experimental. |
| **Personalized learning** | Daily and weekly plans based on topic evidence, learning preferences and available time, with reviewed resources, practice activities and feedback. |
| **Recalla AI** | A floating assistant and full-screen workspace with account-scoped history, contextual prompts and rule-based guidance. Server-side Gemini, Groq and optional Ollama adapters are implemented. Cloud use requires permission per provider, and tutoring pauses during active formal assessments. |
| **Organisation management** | Workspace switching, owner and team roles, expiring invitations with administrator confirmation, job profiles, versioned requirements, learning assignments and audited CSV exports. Members control which assessment observations they share. |
| **Account security and research controls** | Session authentication, CSRF protection, account and tenant isolation, configurable email verification and recovery, consent-gated research workflows and a predictive ML experiment framework. |

## Screenshots

These are local captures from the running application with disposable demo data.

**Organisation workspace** · Team coverage, competency requirements and reassessment status.

<img src="docs/screenshots/organisation-desktop.png" alt="StillSkilled organisation dashboard showing team and assessment evidence coverage" width="880">

**Recalla AI** · The mobile assistant in rule-based mode.

<img src="docs/screenshots/recalla-mobile.png" alt="StillSkilled Recalla mobile assistant showing suggested learning prompts and personal-context controls" width="300">

## Architecture

```mermaid
flowchart LR
    Browser["Browser · React and TypeScript"]
    subgraph Release["Configured single-origin release"]
        Web["Gunicorn · Django"]
        Assets["WhiteNoise · compiled frontend and admin assets"]
        API["Django REST Framework · session + CSRF"]
        Learning["Assessments · learning · retention"]
        Orgs["Organisations · roles · evidence grants"]
        Recalla["Recalla · rule-based guidance and provider adapters"]
        Web --> Assets
        Web --> API
        API --> Learning
        API --> Orgs
        API --> Recalla
    end
    Browser --> Web
    API --> DB[("PostgreSQL · accounts and workspace records")]
    Learning --> DB
    Orgs --> DB
    Recalla --> DB
    Recalla -. "Optional · per-provider authorisation" .-> Cloud["Gemini or Groq"]
    Recalla -. "Optional · trusted local or self-hosted endpoint" .-> Ollama["Ollama"]
```

Local development uses Vite to serve the frontend and proxy relative `/api/` requests to Django. In the release configuration, Django serves React routes and the API from one origin. Access checks run on the server, and PostgreSQL constraints reinforce tenant and assessment integrity. Recalla uses personal learning context inside organisation workspaces.

| Layer | Technologies |
| --- | --- |
| Frontend | React, TypeScript, Vite, Tailwind CSS, React Router, Recharts |
| Backend | Python 3.12, Django, Django REST Framework |
| Data | PostgreSQL, psycopg, Django ORM and migrations |
| Testing | Django test runner, Playwright, PostgreSQL smoke tests |
| Release | Docker, Gunicorn, WhiteNoise; Render and Neon are the planned hosts |

## Verification

| Local release check | Verified result |
| --- | --- |
| Django | **163 tests passed** |
| Playwright | **50 passing test executions** across two runs of the same 25 scenarios, one in development and one in production preview |
| Same-origin browser smoke | Login, protected-route refresh, static caching and API/asset 404s |
| PostgreSQL | Fresh initialization, safe rerun and private backup restoration into a disposable database |

The team listing went from **44 to 5 SQL queries** for a 20-team response in an isolated SQLite benchmark. [Performance report](docs/PERFORMANCE_REPORT.md)

## Run locally

Use Python 3.12, Node.js 22.13 or newer in the 22.x series, and a running PostgreSQL 18 server. The commands below use PowerShell from a fresh clone’s root. On macOS or Linux, use `npm` and `npx` in place of `npm.cmd` and `npx.cmd`.

**1. Create the environment and install dependencies**

```powershell
conda create --name skillexpiry python=3.12 -y
conda activate skillexpiry
python -m pip install -r backend/requirements-dev.txt
npm.cmd ci
```

**2. Create a dedicated local database**

Connect with `psql -U postgres -d postgres` as your local PostgreSQL administrator, then run these commands in `psql`. The password prompt keeps the password out of the SQL command.

```sql
CREATE ROLE skillexpiry_user LOGIN;
\password skillexpiry_user
CREATE DATABASE skillexpiry_db OWNER skillexpiry_user;
```

Copy the [local environment template](backend/.env.example) to `backend/.env`. Set `DB_PASSWORD` to the role password and `DJANGO_SECRET_KEY` to a locally generated random key of at least 50 characters. Keep the template’s loopback host and port, database name, role and `DJANGO_DEBUG=true` for local HTTP. Keep `backend/.env` private. Rule-based Recalla works without an API key.

```powershell
if (-not (Test-Path backend/.env)) {
    Copy-Item backend/.env.example backend/.env
}
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

**3. Initialize and start**

```powershell
python backend/manage.py prepare_release --initialize --settings=config.settings.local
python backend/manage.py runserver 127.0.0.1:8000
```

The initializer applies migrations, seeds the catalogues and verifies the database guards. In a second terminal, run `npm.cmd run dev`, then open [localhost:5173](http://localhost:5173) and register a local account.

<details>
<summary>Run the verification suites</summary>

```powershell
python backend/manage.py test --settings=config.settings.test
npm.cmd run lint
npm.cmd run build
npx.cmd playwright install chromium
$env:SKILLEXPIRY_TEST_PYTHON = (Get-Command python).Source
$env:SKILLEXPIRY_TEST_PREVIEW = '0'
npm.cmd test
$env:SKILLEXPIRY_TEST_PREVIEW = '1'
npm.cmd test
Remove-Item Env:SKILLEXPIRY_TEST_PREVIEW
```

The automated suites use isolated test databases. The deployment guide covers the single-origin release build, PostgreSQL verification and deployment commands.

</details>

## Release status and roadmap

- **Implemented and locally verified:** the core product and single-origin release configuration. The controlled release has closed public registration and disabled email delivery.
- **Next:** deploy to Render and Neon, then check the container startup, hosted HTTPS, database persistence and backups. **Cloud deployment is pending. Hosted Gemini generation is unverified.**
- **Research:** collect sufficient qualifying, consented assessment data, then train and evaluate predictive ML candidates against held-out baselines. No predictive model is approved. Retention estimates and assessment outcomes require further validation before use in high-stakes decisions.

## Documentation

Browse the [documentation directory](docs/) for the full technical history and operator guides.

| Topic | References |
| --- | --- |
| Release and deployment | [Deployment guide](docs/DEPLOYMENT_GUIDE.md) · [Release checklist](docs/RELEASE_CHECKLIST.md) · [v1.0.0 notes](docs/RELEASE_NOTES_v1.0.0.md) |
| Architecture and security | [API specification](docs/API_SPECIFICATION.md) · [Database schema](docs/DATABASE_SCHEMA.md) · [Security audit](docs/SECURITY_AUDIT_REPORT.md) |
| Product and evidence | [Adaptive assessments](docs/ADAPTIVE_ASSESSMENT_ENGINE.md) · [Learning recommendations](docs/LEARNING_RECOMMENDATION_ENGINE.md) · [Organisation privacy](docs/ORGANISATION_PRIVACY.md) |
| Recalla and research | [Recalla architecture](docs/RECALLA_AI_ARCHITECTURE.md) · [Retention evidence policy](docs/RETENTION_EVIDENCE_POLICY.md) · [ML training readiness](docs/ML_TRAINING_READINESS.md) |
| Project history | [Development roadmap](docs/DEVELOPMENT_ROADMAP.md) · [Brand guidelines](docs/BRAND_GUIDELINES.md) |

## Author

Built by [@itsanaspc](https://github.com/itsanaspc).
