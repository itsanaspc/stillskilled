# StillSkilled

**You learned it. Can you still do it?**

**StillSkilled – Intelligent Skill Retention and Competency Management Platform**

Track professional skills, log your practice, and measure performance with timed, server-graded assessments. Django sessions protect the PostgreSQL-backed workspace. Organisation workspaces provide scoped team management, competency requirements, learning assignments and reports based on evidence members choose to share. Sample quizzes, simulated analytics and sample certifications remain in separate demo views.

Phase 6.3 adds a gated experiment runner, model registry and controlled assessment-score prediction service. The member workspace continues to report measured scores and experimental Phase 5 retention separately. Live prediction is unavailable until eligible research data and an approved model exist. Use the existing database, role, Conda environment, and backend environment file.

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

Run Django from the repository root with Conda active. The seed commands can be rerun safely.

```powershell
python backend/manage.py migrate --noinput
python backend/manage.py seed_skill_catalogue
python backend/manage.py seed_assessments
python backend/manage.py seed_expanded_assessments
python backend/manage.py seed_learning
python backend/manage.py validate_question_bank
python backend/manage.py verify_database --require-schema
python backend/manage.py runserver 127.0.0.1:8000
```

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
python backend/manage.py migrate --check
Push-Location backend
python manage.py test --settings=config.settings.test
Pop-Location
npm.cmd run lint
npm.cmd run build
npx.cmd playwright install chromium
npm.cmd test
```

The Django and browser test suites select isolated SQLite settings explicitly. The browser test runner manages loopback servers on ports 8090 and 5190, with a scratch SQLite file under `.qa/`. Set `SKILLEXPIRY_TEST_PYTHON` to the full Conda Python path if needed, or activate the Conda environment first. To use an installed Chrome, set `$env:SKILLEXPIRY_TEST_BROWSER_CHANNEL = 'chrome'` before `npm.cmd test`. Run the browser suite against a built frontend by setting `$env:SKILLEXPIRY_TEST_PREVIEW = '1'` after the build.

For the controlled PostgreSQL assessment smoke test, run `python tests/postgres_assessment_smoke.py` after migrating and seeding. It uses the existing development database, checks concurrent submission and database guards, then removes its two synthetic accounts and their records.

Run `python tests/postgres_retention_smoke.py` to verify concurrent snapshot generation and evidence protection on the same database. Its synthetic records are also removed. The snapshot command is optional for live estimates. Run `python backend/manage.py refresh_retention --dry-run` to see eligible captures, then `python backend/manage.py refresh_retention` to record the first snapshot per active skill that UTC day.

Run `python tests/postgres_research_smoke.py` to check the Phase 6.1 guards, consent and exposure on PostgreSQL. Synthetic writes roll back. Check aggregate readiness with `python backend/manage.py ml_data_readiness` or `python backend/manage.py export_ml_dataset --dry-run`. An authorized operator can explicitly export to a new subdirectory of `.research-exports`. [Export commands](docs/DATASET_READINESS.md)

### Optional research preparation

```powershell
conda activate skillexpiry
python -m pip install --only-binary=:all: -r backend/requirements-ml.txt
python -m pip check
python tests/postgres_ml_pipeline_smoke.py
python backend/manage.py validate_ml_dataset --source .research-exports/pilot-001
python backend/manage.py ml_dataset_diagnostics --source .research-exports/pilot-001
python backend/manage.py ml_training_readiness --source .research-exports/pilot-001 --protocol chronological
python backend/manage.py prepare_ml_dataset --source .research-exports/pilot-001 --dry-run
```

Use a Phase 6.1 source export before running the last four commands. To save a prepared package, supply a new `--output` directory inside `.research-exports`. No eligible rows means metadata only. The package contains no fitted preprocessing or model artifacts. [Operator workflow](docs/DATASET_READINESS.md)

### Experimental assessment models

```powershell
python backend/manage.py migrate --noinput
python backend/manage.py ml_model_status
python backend/manage.py list_ml_models
python tests/postgres_ml_experiment_smoke.py
```

To check a specific prepared package, use `train_ml_models --prepared .research-exports/study-chronological --source-export .research-exports/study-source --protocol chronological --dry-run`. Genuine training and approval require a live eligible cohort, a valid prepared package, explicit operator authorization, and held-out baseline comparisons. [Training commands](docs/ML_MODEL_TRAINING.md) · [Registry operations](docs/ML_MODEL_REGISTRY.md)

Skills, practice, saved answers, and results persist for the same account. Add Python under **My Skills**, then select a published assessment under **Assessments**. **Dashboard**, **Analytics**, **Skill Detail**, and **Competency Passport** show the corresponding recorded performance. The local demo reset applies to browser examples and leaves database records intact. Password recovery and email verification remain unavailable.

To verify retention manually, open Python from **My Skills** before completing an assessment. Risk should be unknown and forecast unavailable. Answer at least half the questions in a published check, submit, then revisit the skill for the measured score, relative index and 7-, 30-, and 90-day projections. Logging practice changes the activity summary and can change the recommendation. Try disabling reassessment in **Assessments → Upcoming** and check that the preference persists. Refresh snapshots explicitly to populate the saved history chart.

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
- [Assessment engine](docs/ASSESSMENT_ENGINE.md)
- [Question bank](docs/QUESTION_BANK.md)
- [Grading engine](docs/GRADING_ENGINE.md)
- [Assessment security](docs/ASSESSMENT_SECURITY.md)
- [Assessment validation plan](docs/ASSESSMENT_VALIDATION_PLAN.md)
- [Assessment expansion](docs/ASSESSMENT_EXPANSION.md)
- [Question bank validation](docs/QUESTION_BANK_VALIDATION.md)
- [ML data foundation](docs/ML_DATA_FOUNDATION.md)
- [Research consent](docs/RESEARCH_CONSENT_POLICY.md)
- [Dataset readiness](docs/DATASET_READINESS.md)
- [Research data dictionary](docs/ML_DATA_DICTIONARY.md)
- [Data leakage prevention](docs/ML_DATA_LEAKAGE_PREVENTION.md)
- [ML pipeline architecture](docs/ML_PIPELINE_ARCHITECTURE.md)
- [ML feature engineering](docs/ML_FEATURE_ENGINEERING.md)
- [ML preprocessing](docs/ML_PREPROCESSING.md)
- [ML dataset splitting](docs/ML_DATASET_SPLITTING.md)
- [ML training readiness](docs/ML_TRAINING_READINESS.md)
- [ML evaluation strategy](docs/ML_EVALUATION_STRATEGY.md)
- [Experiment engine](docs/ML_EXPERIMENT_ENGINE.md)
- [Model training](docs/ML_MODEL_TRAINING.md)
- [Comparison baselines](docs/ML_BASELINE_MODELS.md)
- [Model evaluation](docs/ML_MODEL_EVALUATION.md)
- [Model registry](docs/ML_MODEL_REGISTRY.md)
- [Model security](docs/ML_MODEL_SECURITY.md)
- [Invalidation](docs/ML_MODEL_INVALIDATION.md)
- [Prediction service](docs/ML_PREDICTION_SERVICE.md)
- [Model card template](docs/ML_MODEL_CARD_TEMPLATE.md)
- [ML pipeline security](docs/ML_PIPELINE_SECURITY.md)
- [Retention engine](docs/RETENTION_ENGINE.md)
- [Retention model](docs/RETENTION_MODEL.md)
- [Retention evidence policy](docs/RETENTION_EVIDENCE_POLICY.md)
- [Recommendations](docs/RECOMMENDATION_ENGINE.md)
- [Retention validation plan](docs/RETENTION_VALIDATION_PLAN.md)
- [Security plan](docs/SECURITY_PLAN.md)
- [Development roadmap](docs/DEVELOPMENT_ROADMAP.md)
- [AI strategy](docs/AI_STRATEGY.md)

## Personalized learning plans

Phase 6.4 provides rule-based learning recommendations regardless of research participation or model availability. Open **Learning Plan** in your signed-in workspace, save your time budget and learning days, then generate a daily or weekly plan.

```powershell
Set-Location 'E:\SaaS Project'
conda activate skillexpiry
python backend/manage.py migrate --noinput
python backend/manage.py seed_skill_catalogue
python backend/manage.py seed_assessments
python backend/manage.py seed_expanded_assessments
python backend/manage.py seed_learning
python tests/postgres_learning_smoke.py
```

The [learning engine guide](docs/LEARNING_RECOMMENDATION_ENGINE.md) explains inputs and evidence limits. See [Personalized learning plans](docs/PERSONALIZED_LEARNING_PLANS.md), [Ranking](docs/RECOMMENDATION_RANKING.md) and [Validation](docs/RECOMMENDATION_VALIDATION_PLAN.md).


## Adaptive assessments

Phase 6.5 adds a separate adaptive mode under **Assessments**. Track an eligible catalogue skill, choose **Adaptive Assessment**, and submit one response at a time. The release includes 120 adaptive questions across eight subjects. The observed score describes the delivered questions. Adaptive topic observations can inform learning recommendations, while standard results continue to supply comparable retention and research evidence under the existing policies.

```powershell
Set-Location 'E:\SaaS Project'
conda activate skillexpiry
python backend/manage.py migrate --noinput
python backend/manage.py seed_skill_catalogue
python backend/manage.py seed_adaptive_assessments
python backend/manage.py seed_adaptive_assessments --check
python backend/manage.py validate_question_bank
python tests/postgres_adaptive_smoke.py
python -m pip check
Push-Location backend
python manage.py test --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
Pop-Location
python -m ruff check backend tests
npm.cmd run lint
npm.cmd run build
$env:SKILLEXPIRY_TEST_PYTHON = (Get-Command python).Source
$env:SKILLEXPIRY_TEST_BROWSER_CHANNEL = 'chrome'
npm.cmd test
$env:SKILLEXPIRY_TEST_PREVIEW = '1'
npm.cmd test
Remove-Item Env:SKILLEXPIRY_TEST_PREVIEW
```

Start the backend with `python backend/manage.py runserver` and the frontend with `npm.cmd run dev` in separate terminals. See [Adaptive engine](docs/ADAPTIVE_ASSESSMENT_ENGINE.md), [Selection policy](docs/ADAPTIVE_SELECTION_POLICY.md), [Security](docs/ADAPTIVE_ASSESSMENT_SECURITY.md) and [Validation plan](docs/ADAPTIVE_ASSESSMENT_VALIDATION_PLAN.md).


## Recalla AI

Phase 6.6 adds the account-scoped Recalla learning assistant. The default rule-based mode works without external credentials. For public use the hosted Django backend can call Gemini or Groq using backend environment variables. Ollama is optional and intended for a trusted local or self-hosted instance. Users grant cloud authorization per provider inside the app.

```powershell
Set-Location 'E:\SaaS Project'
conda activate skillexpiry
python backend/manage.py migrate --noinput
python backend/manage.py runserver
```

Run `npm.cmd run dev` in a second terminal. Open **Recalla AI** after signing in.

```powershell
python tests/postgres_recall_smoke.py
python backend/manage.py check
python backend/manage.py migrate --check
python -m pip check
python -m ruff check backend tests
python -m ruff format --check backend/recalla tests/postgres_recall_smoke.py
Push-Location backend
python manage.py test --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
Pop-Location
npm.cmd run lint
node node_modules/typescript/bin/tsc --noEmit
npm.cmd run build
$env:SKILLEXPIRY_TEST_PYTHON = (Get-Command python).Source
$env:SKILLEXPIRY_TEST_BROWSER_CHANNEL = 'chrome'
npm.cmd test
$env:SKILLEXPIRY_TEST_PREVIEW = '1'
npm.cmd test
Remove-Item Env:SKILLEXPIRY_TEST_PREVIEW
```

[Architecture](docs/RECALLA_AI_ARCHITECTURE.md) · [Provider setup](docs/RECALLA_PROVIDER_SETUP.md) · [Security](docs/RECALLA_SECURITY.md) · [Privacy](docs/RECALLA_PRIVACY.md) · [Hosting](docs/RECALLA_DEPLOYMENT.md) · [User guide](docs/RECALLA_USER_GUIDE.md)

## Phase 7 organisation workspaces

Select **Create organisation** in the authenticated workspace switcher. Invitation links are copyable. A recipient must claim the link using the intended account and be independently identity-confirmed by an administrator before activation. Workspaces share PostgreSQL storage and enforce tenant, role and object scope on every API request. Members choose which eligible assessment observations to share.

[User guide](docs/ORGANISATION_USER_GUIDE.md) · [Architecture and verification commands](docs/ORGANISATION_ARCHITECTURE.md) · [Evidence privacy](docs/ORGANISATION_PRIVACY.md)

## Phase 8 security and production readiness

Use `config.settings.local` for local development. Account verification and password recovery are opt-in. Local console mail is available for disposable accounts. Production account email requires explicitly configured TLS SMTP and HTTPS links.

Before a controlled rollout, use `config.settings.production`, complete the hosting checks and verify the intended email and AI-provider configuration. The Phase 8 work was verified locally.

[Security audit](docs/SECURITY_AUDIT_REPORT.md) · [Account security](docs/ACCOUNT_SECURITY.md) · [Production checklist and commands](docs/PRODUCTION_READINESS_CHECKLIST.md)

## v1.0 controlled release

**Live demo** · Pending an authorised Render deployment.

StillSkilled supports personal skill and practice tracking, timed standard and adaptive assessments, experimental retention estimates, personalized learning, and organisation competency workspaces. Teams and job profiles scope requirements, and members control which evidence is shared. Recalla can use rule-based guidance or an explicitly authorised server-side provider.

The release uses React, Vite and TypeScript for the frontend, Django REST Framework and Django sessions for the API, and PostgreSQL for persistent data. The Docker image builds React and serves it with Django and WhiteNoise at one origin. Render Free is the web target and Neon Free is the database target. Free hosting can sleep, and its disk is ephemeral. Monitor service, database and provider allowances in their dashboards.

The controlled profile uses explicit hosts, HTTPS, CSRF protection, secure cookies, opt-in evidence and closed public registration. Account email remains disabled. Recalla credentials belong only in server environment variables. Assessment results are observations and the retention engine is experimental. No predictive ML model has been approved, and hosted Gemini requires a separate smoke test.

### Local verification

The release passed 163 Django tests, 25 Playwright development tests and 25 production-preview tests. A separate Chromium check exercised same-origin login, direct navigation, refresh, and static and API routing. PostgreSQL verification covered a private backup restoration and idempotent initialization of a fresh database. Docker image startup and hosted checks are pending.

The Phase 8 team-list optimization reduced a 20-team response from 44 SQL queries to 5 in an isolated SQLite test. [Performance report](docs/PERFORMANCE_REPORT.md)

### Screenshots

Local captures using disposable test data.

[Organisation workspace on desktop](docs/screenshots/organisation-desktop.png) · [Recalla on mobile](docs/screenshots/recalla-mobile.png)

[Deployment guide](docs/DEPLOYMENT_GUIDE.md) · [Release checklist](docs/RELEASE_CHECKLIST.md) · [v1.0.0 release notes](docs/RELEASE_NOTES_v1.0.0.md)
