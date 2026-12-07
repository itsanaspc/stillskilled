# API specification

All routes below use `/api/v1/`. Requests with a body use JSON. Profile and authentication responses are marked private and non-cacheable. Unsafe requests must send `X-CSRFToken` with a fresh token from the CSRF endpoint and include same-origin cookies.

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
