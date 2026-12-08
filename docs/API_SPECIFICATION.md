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
