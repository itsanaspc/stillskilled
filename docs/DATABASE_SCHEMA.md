# Database schema

StillSkilled uses the existing `skillexpiry_user` role and `skillexpiry_db` database at `localhost:5432`. The connection role is distinct from a Django platform administrator. The rebrand requires no schema migration.

## Initial schema

| Table | Fields and constraints |
| --- | --- |
| `accounts_user` | UUID primary key, normalized unique email, first and last names, optional job title, company and bio, password hash, account status flags, registration timestamp and last login |
| `accounts_user_groups`, `accounts_user_user_permissions` | Django's group and direct permission relations |
| `core_authattemptwindow` | HMAC key primary key, indexed window expiration, non-negative attempt counter |
| `django_session` | Expiring server-managed sessions |
| Django framework tables | Migration history, permissions, content types and administrator action logs |
| `skills_skillcategory` | Unique name and slug, description, activation flag, and timestamps |
| `skills_skill` | Category, source, optional private owner, display and normalized names, activation, and timestamps |
| `skills_userskill` | Account, tracked entry, nullable personal proficiency, priority, learning objective, notes, archive and date fields |
| `practice_practicelog` | Tracked skill, timestamp, duration, activity type, notes, ratings, and timestamps |
| `skills_competencyevidence` | Tracked skill, source, numeric value, timestamp, notes, and creation date |

The application lowercases and trims emails. A functional unique index on `LOWER(email)` enforces case-insensitive uniqueness even on writes that bypass the model's save method. The initial accounts migration establishes the custom user before dependent migrations use it. Organisation privileges live in separate tenant membership records, with no organisation role field on the global user.

Phase 3 adds two partial unique indexes for system and private skill names and a unique account-to-skill relation. Checks enforce the source/owner pairing, portfolio priority and proficiency, practice ranges and activity type, and the evidence value range for each source. Composite indexes cover catalogue category and activation, portfolio account/status/add date, and practice/evidence per skill and event timestamp. Existing tables and account records are preserved by the additive migrations.

## Phase 4 assessment schema

| Table | Responsibility and integrity |
| --- | --- |
| `assessments_assessment`, `assessments_assessmentversion` | Catalogue skill and stable identity with numbered versions and one published version at a time. PostgreSQL protects published snapshots and metadata. |
| `assessments_question`, `assessments_questionversion`, `assessments_questionoption` | Stable bank identity, numbered content and rubrics, and ordered options. |
| `assessments_assessmentitem` | Ordered link between an assessment version and a question version, with unique placement and membership. |
| `assessments_assessmentattempt` | Account, tracked skill, pinned version, status and timestamps. Checks enforce the time range and status/timestamp pairing. A partial unique constraint permits one in-progress attempt per track. |
| `assessments_assessmentresponse` | One answer, marks and feedback per question version per attempt. |
| `assessments_assessmentresult` | One grade per attempt, bounded marks and percentages, grader identity and completion timestamp. |
| `assessments_assessmentschedule` | One interval preference per tracked skill with interval and enabled/date checks. |
| `skills_competencyevidence.assessment_result_id` | Unique protected FK required for assessment evidence and excluded from self-reports. A PostgreSQL trigger checks the result's tracked skill, value and date. |

The migration graph adds `assessments.0001_initial`, `skills.0002_competencyevidence_assessment_result_and_more` and `assessments.0002_postgresql_guards`. The last migration installs triggers on PostgreSQL. Indexes support history, attempt status, and schedule date queries.

## Phase 5 retention schema

| Table | Responsibility and integrity |
| --- | --- |
| `retention_retentionconfiguration` | Append-only configuration version, algorithm, assumed half-life, ordered risk thresholds, coverage, recency, comparable attempts, practice gap, change reason and creation time. |
| `retention_skillretentionsnapshot` | Tracked skill, optional assessment evidence, protected config reference, UTC day, time, bounded index, risk, evidence quality and copied parameters and provenance. Unique per tracked skill and UTC day. |

`retention.0001_initial` creates the tables and constraints. `retention.0002_initial_policy_and_guards` creates the initial configuration and installs PostgreSQL guards. A known snapshot references assessment evidence for the same tracked skill. Source deletion can clear the foreign key, leaving the copied inputs intact. The original grades and competency evidence stay in their existing tables.

## Phase 6.1 assessment metadata and research

`assessments.0003_assessmentversion_form_group_and_more` adds subject and form-group metadata to assessment versions, and topic, subtopic and objective to question versions. Existing snapshots remain intact. `assessments.0004_bank_guards` protects locked question versions, options and published membership in PostgreSQL. Exposure derives from existing pinned snapshots and attempt timestamps.

| Table | Responsibility |
| --- | --- |
| `research_researchconsentevent` | Policy-versioned opt-in and withdrawal events indexed by account and UTC recency. PostgreSQL rejects updates. Account erasure removes linked personal history. |
| `research_researchprivacymarker` | A single account-free timestamp for the most recent withdrawal or participating-account erasure. Used to invalidate exports. |

The three research migrations create both tables, initialize the marker and install the audit guard. The dataset derives pairs at read time and has no separate pair table.

## Phase 6.3 experimental model lifecycle

`research.0004_modelexperiment_modelholdoutuse_and_more` adds `research_modelexperiment` and `research_modelholdoutuse`. The experiment stores lifecycle status, operator and approval metadata, protocol, prepared dataset identifier, source cutoff and manifest/model digests. A partial unique constraint permits one approved model. Holdout reservations are per-protocol HMAC digests of pair and attempt references, with unique constraints that prevent repeat confirmation. No raw model weights, predictions or personal research rows are stored in these tables.

## PostgreSQL verification

Run these commands from the backend directory with the Conda environment active and credentials configured.

```powershell
python manage.py verify_database
python manage.py migrate
python manage.py seed_skill_catalogue
python manage.py seed_assessments
python manage.py verify_database --require-schema
python manage.py showmigrations
python manage.py makemigrations --check --dry-run
python manage.py migrate --check
```

The verification command checks the dedicated database, role, non-superuser status, listener port, schema permissions and, when requested, user indexes. Migrations create the application tables and indexes in the existing schema. Expired authentication counters can be removed with `python manage.py prune_auth_windows`. Django provides `python manage.py clearsessions` for expired sessions.

## Phase 6.4 learning schema

`Preference` is one-to-one with the account. Each `Goal` references a unique preference and tracked skill pair. `Topic` has a unique catalogue skill and slug. `Resource` and `ActivityTemplate` link to topics and have stable unique slugs. `Prerequisite` relates skills or topic pairs, with separate conditional uniqueness and serialized required-cycle validation.

`Plan` is unique per user and local calendar day. `Item` references a plan and tracked skill, stores a recommendation snapshot and policy, preserves time estimates and reported duration separately, and can link to a unique practice log and successor. Conditional uniqueness excludes cancelled rows to preserve replaced recommendations. `Event` appends state transitions and feedback to the owned item. All application migrations are additive.


## Phase 6.5 adaptive assessments

Migration `assessments.0005_adaptive_assessments` creates four additive tables. Migration `assessments.0006_adaptive_guards` adds one pending assignment per attempt and PostgreSQL snapshot and response guards.

| Model | Responsibilities and constraints |
| --- | --- |
| `AdaptiveBankItem` | Maps an existing question version to the tracked catalogue skill and display subject. Stores publication and review state. The content uses the existing version, options, rubric and publication lock. |
| `AdaptiveAttempt` | References the account-owned skill membership. Contains the immutable deadline, policy, frozen pool and starting context. A terminal record has one immutable result JSON summary and a finish timestamp. A partial unique index permits one open attempt per membership. |
| `AdaptiveAssignment` | Holds one position and stable item identity within an attempt, a unique opaque UUID, and an audit record. Submission fills answer, grade and time together. Unique constraints prevent repeated positions or question identities. |
| `AdaptiveStart` | Records the client request UUID and resulting attempt. Its unique key is the membership plus request UUID. |

The PostgreSQL guards check membership in the frozen pool, grade bounds, valid timing, the configured question limit and write-once fields. The full snapshot keeps answer material private and preserves attempts through bank version changes. History queries omit the snapshot. Account data deletion cascades through the membership to adaptive sessions, receipts and assignments. The fixed-form evidence, retention and research tables have no adaptive result linkage.


## Phase 6.6 Recalla

`recalla.0001_initial` creates the following tables.

| Model | Data and constraints |
| --- | --- |
| `Preference` | One row per account, with explicitly allowed cloud providers, disclosure version and update time. |
| `Conversation` | Account-scoped UUID, title, and timestamps. A composite index supports per-account history. |
| `Turn` | A user request and its paired assistant reply, provenance and timestamps. Conversation plus request UUID is unique. A partial unique constraint permits one pending row in each conversation and transactional account locking serializes claims across its conversations. State checks constrain the pending, ready and failed fields. Conversation deletion cascades to all turns. |
| `Counter` | User-independent counts by UTC day/provider/outcome, a shared lease-allocation lock, and provider cooldown timestamps. |
| `ProviderLease` | An expiring slot per live upstream call. Independent leases ensure deleting a conversation cannot immediately free an in-flight provider slot. |

The existing hashed request windows enforce account message rates. Stored replies include the safe facts and references the user saw. There are no links to training exports, competency evidence or model registry tables.

## Phase 7 organisation schema

| Tables | Responsibility |
| --- | --- |
| `organisations_organisation`, `organisations_membership` | UUID tenant and unique account-per-tenant membership. Partial unique owner constraint and deferred active-owner guard. |
| `organisations_invitation` | Expiring SHA-256 token digest, target email, scoped role and optional team, claim and revocation stamps. |
| `organisations_team`, `organisations_teammembership` | Status, department and unique member links. The membership role controls management authority. |
| `organisations_jobrole`, `organisations_memberjobrole` | Tenant job profiles and member links, independent from application authorization. |
| `organisations_requirement`, `organisations_requirementversion` | Skill and immutable organisation/team/job scope, numbered threshold versions with bounded inputs. |
| `organisations_evidencegrant` | Membership-to-result authorization by reference, with revocation. |
| `organisations_assignment` | Membership, optional team and pinned requirement version, typed learning target and completion state. |
| `organisations_auditevent` | Tenant, actor, event, object identifier and time. |

Migrations `organisations.0001_initial` and `0002_postgresql_boundaries` are additive. Constraints and PostgreSQL triggers supplement service-level isolation. Archive paths preserve membership and competency history. The tenant app protects referenced records while evidence links cascade when their source result is deleted.
