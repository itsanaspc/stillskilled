# API specification

The StillSkilled API uses the existing `/api/v1/` contract. Requests with a body use JSON. Profile and authentication responses are marked private and non-cacheable. Unsafe requests must send `X-CSRFToken` with a fresh token from the CSRF endpoint and include same-origin cookies.

| Method | Path | Auth | Success |
| --- | --- | --- | --- |
| GET | `/auth/csrf/` | Public | `200` with `csrf_token` and CSRF cookie |
| POST | `/auth/register/` | Public | `201` with the individual account profile and session cookie |
| POST | `/auth/login/` | Public | `200` with the account profile and session cookie |
| POST | `/auth/logout/` | Session | `204`, session invalidated |
| GET | `/me/` | Session | `200` with the authenticated account profile |
| PATCH | `/me/` | Session | `200` with the updated authenticated account profile |
| GET | `/liveness/` | Public | `200` with `{"status":"ok"}` |

Registration accepts `email`, `password`, `first_name` and `last_name`. Login accepts `email` and `password`. PATCH accepts any subset of `first_name`, `last_name`, `job_title`, `company` and `bio`. Unknown or read-only fields are rejected. Phones, addresses, roles and credentials are outside this profile contract.

The profile response contains `id`, `email`, the five profile fields, `date_joined`, `last_login`, `access_category` and `account_status`. IDs are UUIDs and timestamps use ISO 8601. The response contains no password or session key.

| Status | Meaning |
| --- | --- |
| 400 | Validation errors by field or a short `detail` message |
| 401 | Invalid login credentials with `invalid_credentials` |
| 403 | Missing session with `not_authenticated` or invalid CSRF with `csrf_failed` |
| 409 | Registration conflict with `email_unavailable` |
| 429 | Rate limit with `rate_limited` and a `Retry-After` header |

Django REST Framework uses 403 for an unauthenticated request when using session authentication. [DRF authentication](https://www.django-rest-framework.org/api-guide/authentication/#sessionauthentication)

Password recovery and email verification have no active endpoints in this phase.

## Phase 3 workspace API

Each route below requires an authenticated session. Send the masked CSRF token on every mutation. Collection routes return standard page envelopes with `count`, `next`, `previous`, and `results`. Use `page` and `page_size` to navigate.

| Method | Path under `/api/v1/` | Purpose |
| --- | --- | --- |
| GET | `skill-categories/` | Browse active categories |
| GET | `skills/` | Search active system and owned private skills with `q`, `category` slug, and `source` |
| POST | `skills/custom/` | Create and track a private skill atomically |
| PATCH | `skills/custom/{skill_id}/` | Edit an owned private skill's name, description, or category |
| GET, POST | `me/skills/` | List the portfolio or track an available skill |
| GET, PATCH | `me/skills/{id}/` | Retrieve or edit a tracked skill's personal fields |
| POST | `me/skills/{id}/archive/` | Archive the tracked relation |
| POST | `me/skills/{id}/restore/` | Restore the tracked relation |
| GET, POST | `me/skills/{id}/evidence/` | List dated evidence or append a self-report |
| GET, POST | `me/practice-logs/` | List or create practice records |
| GET, PATCH, DELETE | `me/practice-logs/{id}/` | Retrieve, edit or delete a practice record |
| GET | `me/practice-logs/stats/` | Read filtered UTC totals and weekly activity |
| GET | `me/dashboard/` | Read portfolio counts, practice totals, history previews, and proficiency distribution |

### Request fields

- A custom catalogue entry accepts `name`, integer category ID as `category`, and optional `description`. Creation returns the tracked portfolio row. Editing returns the updated catalogue entry.
- Portfolio creation requires integer catalogue ID `skill` and accepts optional `proficiency` (1–5 or null), `priority` (`low`, `normal`, `high`), `objective`, and `notes`. Only those four personal fields can be patched. Portfolio list filters include `q`, `category`, `status=active|archived|all`, and `sort=name|recent|added`. Archive and restore accept an empty body.
- Practice creation requires `user_skill` (tracked row ID), `practised_at` (timezone-aware ISO 8601), `duration_minutes` (1–480), and `activity_type` (`exercise`, `project`, `review`, `course`, or `other`). Optional `notes`, `confidence`, and `difficulty` are editable. The tracked row is fixed after creation. History and stats accept `skill` (tracked row ID), `from_date`, and `to_date` (inclusive UTC dates).
- Evidence creation accepts `value` (1–5), `measured_at` (timezone-aware ISO 8601), and optional `notes`. The server fixes the source to `self_reported`.

Successful creation returns 201, reads and edits return 200, and practice deletion returns 204. Validation errors return 400, authentication and CSRF failures return 403, foreign or missing detail objects return 404, and duplicate tracking or new records against archived skills return 409. The default portfolio and catalogue page size is 20 and the maximum is 100.
## Phase 4 assessment API

All paths below are relative to `/api/v1/`. The existing Django session and CSRF contract applies. Assessment list endpoints accept `page` and `page_size` and return `count`, `next`, `previous`, and `results`.

| Method and path | Input and response |
| --- | --- |
| `GET assessments/` | Filter by catalogue `skill` ID and `difficulty` (`beginner`, `intermediate`, `advanced`). Returns published metadata and the caller's active `user_skill` ID when tracked. |
| `GET assessments/{id}/` | Current published version metadata, scope, duration, threshold and active tracked skill ID. |
| `POST assessments/{id}/start/` | `{ "user_skill": 42 }`. Returns a new attempt with 201 or resumes an existing attempt on the same assessment with 200. |
| `GET me/assessment-attempts/` | Filter by `user_skill` and `status` (`in_progress`, `completed`, `expired`). Returns attempt summaries. |
| `GET me/assessment-attempts/{id}/` | Attempt timestamps, effective status and server time. An open attempt includes participant-safe questions and saved answers. |
| `PATCH me/assessment-attempts/{id}/responses/` | `{ "responses": [{ "question_id": 12, "answer": 34 }] }`. Saves only supplied answers and returns the current attempt. |
| `POST me/assessment-attempts/{id}/submit/` | Same payload shape. Use an empty array to submit the saved state. Returns the immutable result summary, including on repeated submission. |
| `GET me/assessment-attempts/{id}/exposure/` | Owner-only question identities and versions, assignment count, topic tags and count assigned in earlier attempts. Contains no answers or rules. |
| `GET me/assessment-attempts/{id}/result/` | After completion, returns marks, percentage, pass outcome, scope, difficulty, grading method/version, completion time and question feedback with practice topics. |
| `GET me/skills/{id}/assessment-history/` | Paginated result summaries for an owned tracked skill. |
| `GET me/assessment-schedule/` | Paginated preferences for active tracked skills, including enabled state and recommended dates. |
| `GET me/assessment-schedule/{track_id}/` | `{ "schedule": null }` before setup or the saved schedule in `schedule`. |
| `PATCH me/assessment-schedule/{track_id}/` | `{ "interval_days": 30, "enabled": true }`. Accepts 14, 30, 60 or 90 days and returns the saved preference. |
| `GET me/assessment-stats/` | `user_skill` optionally scopes completion statistics, the 30 most recent results, and per-skill aggregates. |

`question_id` is the question version ID from the attempt. An answer is an option ID (including for true/false), an array of distinct option IDs, a short string, or `null` for clearing an answer. Format is checked against the question. Results and dashboards read the original published version. The existing dashboard adds an `assessments` summary. The existing evidence response adds an `assessment` field with origin metadata for assessment-derived entries. Evidence creation remains self-report only.

The API returns 400 for invalid fields or answers, 403 for missing authentication or failing CSRF, 404 for unavailable assessments or unowned objects, 409 for expired attempts or conflicting state, and 429 for rate limits. An expired response includes `code: "attempt_expired"`.

## Phase 5 retention API

All routes below are read-only and require an authenticated session. The prefix is `/api/v1/`. Collection routes use `page` and `page_size` with the standard page envelope.

| Path | Purpose |
| --- | --- |
| `GET me/retention/` | Paginated live estimates for active tracks. `ids` accepts up to 100 comma-separated tracked IDs and returns the caller's matching tracks, including archived status for a match. |
| `GET me/retention/summary/` | Active risk counts, configuration and five priority recommendations. |
| `GET me/retention/recommendations/` | Paginated deterministic recommendations with stable priorities and reasons. |
| `GET me/skills/{id}/retention/` | Track estimate, calculation date, config and assumptions, evidence provenance, practice, schedule and recommendation. |
| `GET me/skills/{id}/retention/history/` | Daily captures newest first, with timestamp, configuration, index, recorded inputs and whether the evidence reference is still available. |
| `GET me/skills/{id}/retention/forecast/` | Estimated 7-, 30- and 90-day indices, threshold crossing dates and assumptions. |

The track ID refers to a user's tracked skill, while `catalogue_skill` identifies its skill in the catalogue. Estimated `index` uses a 0–100 scale. The measured percentage is `baseline.score` with distinct result provenance. An insufficient estimate returns `index: null`, `risk: "unknown"`, `quality: "insufficient"`, no baseline, and empty forecast arrays. Archived tracks retain visible history and have no current estimate. Private responses return 403 without a session, 404 for a foreign or missing tracked ID, and 400 for malformed filters. There are no API mutations for this feature.

## Phase 6.1 consent and catalogue

`GET assessments/` also accepts `subject` and `topic` with exact labels from the catalogue. Responses include `subject`, `form_group`, `topics` and `learning_objectives`. Legacy forms can have empty metadata. Exposure counts questions assigned in an attempt, including questions assigned in earlier started attempts.

`GET me/research-consent/` returns the caller's `participating`, current `policy_version`, `recorded_policy_version` and `recorded_at`. The last two are null before a decision. `PATCH me/research-consent/` accepts only a JSON boolean `participating` and the current `policy_version`. Session authentication, CSRF and ownership checks apply. There is no participant-level readiness or export API.

## Phase 6.3 experimental assessment prediction

`GET me/skills/{id}/assessment-prediction/` requires an authenticated member and their owned tracked skill. The optional `attempt` query parameter identifies an owned open attempt for that skill. Foreign skills and attempts return 404. Requests are rate limited per account.

Unavailable results return `status: "unavailable"`, a reason, and `prediction: null`. An eligible approved model returns the raw assessment-score prediction, bounded presentation value, target and model version, labelled experimental. The service accepts no caller-supplied score, predictor rows or artifact paths. Observed scores and Phase 5 retention retain their existing endpoints. [Prediction service](ML_PREDICTION_SERVICE.md)

## Learning API

All paths below are under `/api/v1/`. Session authentication applies to every endpoint. POST and PATCH requests require CSRF.

| Method | Path | Request or response |
| --- | --- | --- |
| GET, PATCH | `me/learning/preferences/` | Defaults or saved preferences. PATCH accepts enabled, daily_minutes, days (Monday = 0), timezone, practice_minutes, max_activities, difficulty, formats, goals. A goals payload replaces the current list. |
| GET | `me/learning/recommendations/` | Paginated priority order; optional tracked `skill` filter. |
| GET | `me/learning/topic-evidence/` | Paginated skill observations; optional tracked `skill` filter. |
| GET | `me/learning/plans/` | Week containing optional local `date` with dates, preferences and existing plans. |
| POST | `me/learning/plans/generate/` | Optional `date`, `weekly`, `regenerate`. Returns the generated or reused plan records. |
| GET | `me/learning/plans/{id}/` | Account-owned day and its item history. |
| POST | `me/learning/items/{id}/{action}/` | `start`, `skip` and `replace` accept empty bodies. `complete` accepts optional `actual_minutes` and `practice_log`. `reschedule` takes `date`. `feedback` takes `value`. |
| POST | `me/learning/feedback/reset/` | Empty body; 204 on success. |
| GET | `me/learning/progress/` | Completion, recorded time and recent completed activities for the week containing optional `date`. |
| GET | `learning/resources/` | Paginated active verified resources, optional catalogue `skill` and `resource_type`. |

Dates use ISO 8601 calendar dates. Successful writes return 200 unless stated. Invalid input returns 400, unauthenticated or CSRF-rejected requests 403, foreign records 404, conflicts 409 and rate-limited generation 429.


## Adaptive assessments (Phase 6.5)

All paths below use the `/api/v1/` prefix, the signed-in session, private responses and the existing CSRF token for POST requests. IDs are positive integers unless marked UUID. Time fields are ISO 8601 UTC.

| Method and path | Request | Response |
| --- | --- | --- |
| `GET me/adaptive-availability/` | No body | `{skills: AdaptiveSkill[]}` for active tracked skills. |
| `GET me/adaptive-attempts/` | Optional `user_skill`, `page` and `page_size` query parameters | `{count, next, previous, results: AdaptiveHistoryRow[]}` ordered newest first. |
| `POST me/adaptive-attempts/` | `{user_skill, request_id, difficulty?}` with a client-generated UUID and optional `beginner`, `intermediate` or `advanced` | `AdaptiveSession`. HTTP 201 for creation and 200 for an existing attempt or a request replay. HTTP 409 if coverage is unavailable. |
| `GET me/adaptive-attempts/{id}/` | No body | Current `AdaptiveSession`. An elapsed attempt is finalized on access. |
| `POST me/adaptive-attempts/{id}/answer/` | `{assignment, answer}` with the current opaque assignment UUID and the answer | Updated `AdaptiveSession`. A replay for a finalized assignment returns current state. |
| `POST me/adaptive-attempts/{id}/finish/` | Empty body | Terminal `AdaptiveSession`, normally `incomplete`. A repeat returns the stored result. |
| `GET me/adaptive-attempts/{id}/result/` | No body | Terminal `AdaptiveSession`. HTTP 409 while the attempt is in progress. |

- `AdaptiveSkill` contains `user_skill`, `skill_id`, `skill_name`, `available`, `duration_minutes`, `minimum`, `maximum` and nullable `resume_attempt`.
- `AdaptiveHistoryRow` contains `id`, `type` (`adaptive`), `status`, `user_skill`, `skill_name`, `started_at`, `expires_at` and nullable `finished_at`. Status is `in_progress`, `completed`, `expired`, `incomplete` or `insufficient_coverage`. History can show elapsed records as expired before a detail request persists the result.
- `AdaptiveSession` adds `server_time`, `minimum`, `maximum`, `answered`, nullable `question` and nullable `result` to the history row. During an active attempt, `result` is null and `question` contains `assignment`, one-based `number`, `kind`, `content`, `difficulty`, maximum `marks` and an `options` array of `{id, content}`. Answer keys, grades and selection details are private. The terminal response has `question: null`.
- For a choice question submit an integer option ID, or an array of distinct option IDs for `multiple`. For `short` submit nonblank text of at most 300 characters. An assignment from another question, a malformed answer or an unexpected field in the start or answer payload returns HTTP 400. Invalid auth or CSRF returns 403, other accounts' records return 404, and limits return 429 with a retry interval.
- `result` contains `type`, `provenance`, `policy`, `status`, `stop_reason` (`target_met`, `question_limit`, `pool_exhausted`, `deadline`, `ended_by_user`), `assigned`, `answered`, `marks_awarded`, `marks_available`, `observed_percentage` (decimal string or null), `difficulty_distribution` (counts by difficulty), `outcomes` (`correct`, `incorrect`, `partial` counts), `topic_coverage` (`topic`, `assigned`, `answered`, `review_suggested` plus `difficulty` for review observations), `missing_required_topics`, `duration_seconds` and `limitations`.


## Recalla AI (Phase 6.6)

Use the prefix `/api/v1/me/recalla/`, an authenticated Django session, and the existing CSRF header for writes. Conversation, turn and request IDs are UUIDs. Tracked-skill and assessment-attempt IDs are positive integers. Times are ISO 8601.

| Method and path | Body and response |
| --- | --- |
| `GET status/` | Returns `enabled`, `assessment_active`, configured `mode`, `max_input_chars`, and `configured_providers` rows with `name`, `mode`, `cooldown`. Configuration status does not perform a health call. |
| `GET, PATCH preferences/` | The PATCH body is `{cloud_providers: ["gemini", "groq"]}` with either, both or neither. Returns the saved providers and `disclosure_version`. |
| `GET, POST conversations/` | GET returns a paginated list. POST accepts `{title?}` and returns the created conversation with 201. |
| `GET, PATCH, DELETE conversations/{id}/` | GET returns one conversation. PATCH accepts `{title}`. DELETE removes the conversation and turns, and returns 204. |
| `GET, POST conversations/{id}/messages/` | GET lists turns newest first. POST accepts the message fields below and returns one turn. A still-running replay returns 202. |
| `POST conversations/{id}/retry/` | Accepts `{turn_id}` and retries a failed or expired claim, retaining the original user message and ID. Returns the current turn state. |
| `POST conversations/{id}/messages/{turn_id}/reveal/` | Accepts `{attempted: true}` for an informal exercise. Returns the turn with its suggested explanation. |

History lists use the standard `count`, `next`, `previous`, `results` envelope, `page` and optional `page_size`. Conversations contain `id`, `title`, `created_at`, and `updated_at`.

A message contains `request_id`, `text`, optional `intent` (`recall`, `progress`, `plan`, `challenge`, `explain`, `review`, or `assessment`), optional `personal_context`, nullable `user_skill`, and nullable `assessment:{type,id}` with type `standard` or `adaptive`. Contextual links use completed attempts. Text defaults to a 1,600-character ceiling. Unknown fields and inconsistent context return 400. Reuse the same request UUID on a transport retry. A changed payload with an existing UUID returns 409.

A turn contains `id`, `request_id`, `status` (`pending`, `ready`, `failed`), `text`, `intent`, `personal_context`, nullable `user_skill`, `created_at`, nullable `answered_at`, and nullable `reply`. Replies contain `text`, `mode` (`cloud`, `local`, `rules`), nullable `provider`, `facts: [{kind,text}]`, `references: [{label,href,external}]`, optional `fallback_reason`, and optional `exercise` and revealed `explanation`.

An active assessment or different pending turn yields 409. Non-owned records return 404. Missing authentication, invalid CSRF and disabled generation return 403. Account quota returns 429. Provider failures may yield a successful rule-based turn, with its provenance and a safe reason. Unexpected reply failures are safe 503 responses and can be retried when a turn was recorded.

## Phase 7 organisation API

Routes below are relative to `/api/v1/`. Org-scoped routes begin with `organisations/{uuid}/`. Writes use session authentication and CSRF. List responses use the standard page-number envelope, with a default of 30 and maximum of 100 rows.

| Route | Methods and purpose |
| --- | --- |
| `organisations/`, `me/organisations/` | GET directory. POST on the first route creates the workspace and active owner. |
| `organisations/accept/` | POST `{token}` to create a pending claim from a matching signed-in account. |
| Org root | GET active workspace summary or owner archive. PATCH settings. |
| `ownership/transfer/`, `ownership/archive/` | POST owner operations. Transfer takes `member`. |
| `members/`, `members/{id}/` | GET memberships, filter with `q`, `role`, `team`. Detail PATCH changes role. DELETE removes access. |
| `members/{id}/activate/` | POST `{identity_confirmed: true}` after an independent identity check. |
| `invitations/`, `invitations/{id}/` | GET metadata, POST email/role/optional team and expiry (1–168 hours), DELETE revokes. The token is returned only on creation. |
| `teams/`, `job-roles/` and `{id}/` | GET, create with POST, edit with PATCH, archive with DELETE on the detail. |
| `teams/{id}/members/`, `job-roles/{id}/members/` | GET authorized membership links, POST `{member}`. DELETE by appending `{member_id}/`. |
| `requirements/`, `requirements/{id}/` | GET, create with POST, publish a new threshold version with PATCH, archive with DELETE. Skill and scope are fixed. |
| `requirements/{id}/versions/` | GET requirement history. |
| `catalogue-options/?skill={id}` | GET published standard forms, topics and reviewed learning materials. |
| `evidence/`, `evidence/{grant_id}/` | GET the caller's eligible results. POST `{result}` grants access. DELETE withdraws. |
| `assignments/`, `assignments/{id}/` | GET scoped assignments (optionally `mine=true`), POST assignment creation, PATCH self-reported completion, DELETE cancellation. |
| `dashboard/`, `analytics/` | GET live metric and review summary. |
| `reports/`, `reports/export/` | GET authorized report rows. POST the export endpoint for CSV. |

Analytics and reports accept scoped `team`, `member` and `requirement` filters. Reports accept `kind=competency` or `kind=assignments`. Exports have fixed filenames and never-cache headers. See the [permission matrix](ORGANISATION_PERMISSIONS.md).
