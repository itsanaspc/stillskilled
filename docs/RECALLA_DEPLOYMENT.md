# Hosting Recalla

Recalla uses the existing StillSkilled deployment layout. Serve Vite's built frontend and forward `/api/` to hosted Django on the same public origin. Route frontend paths such as `/recalla/{id}` to Vite's `index.html`. Use HTTPS and a persistent PostgreSQL database. If a trusted proxy terminates TLS, set `DJANGO_TRUST_PROXY_HTTPS=true` only when the proxy strips incoming `X-Forwarded-Proto`, sets it itself, and blocks direct access to Django. This keeps Django's HTTPS redirect and secure session handling aware of the public scheme. Keep the existing Django secret, database credentials, allowed hosts and trusted HTTPS CSRF origin in the hosting backend environment. Run `python backend/manage.py migrate --noinput` before enabling traffic.

For a public cloud-backed setup, add these backend-only variables. See [Provider setup](RECALLA_PROVIDER_SETUP.md) for the free-tier project and model steps.

| Required setting | Example |
| --- | --- |
| `DJANGO_DEBUG` | `false` |
| `DJANGO_SECRET_KEY` | A random secret of at least 50 characters |
| `DJANGO_ALLOWED_HOSTS` | The public Django hostname or same-origin proxy hostname |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://your-public-host.example` |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | Hosted PostgreSQL credentials and connection settings |
| `RECALLA_ENABLED`, `RECALLA_EXTERNAL_ALLOWED` | `true`, `true` |
| `RECALLA_MODE`, `RECALLA_PRIMARY_PROVIDER` | `cloud`, `gemini` |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Free-tier key and verified eligible model |
| `OLLAMA_ENABLED` | `false` |

For Groq substitute `groq` and set `GROQ_API_KEY` and `GROQ_MODEL`. Use `RECALLA_SECONDARY_PROVIDER` only when a backup is intended. The `RECALLA_TIMEOUT_SECONDS`, `RECALLA_MAX_INPUT_CHARS`, `RECALLA_MAX_OUTPUT_TOKENS`, `RECALLA_HISTORY_TURNS`, `RECALLA_CONTEXT_CHARS`, `RECALLA_USER_PER_MINUTE`, `RECALLA_USER_PER_DAY`, `RECALLA_GLOBAL_PER_DAY`, and `RECALLA_CONCURRENT_REQUESTS` settings have conservative defaults in [the environment example](../backend/.env.example). Leave enough request time on the web server for the Recalla deadline and database operations. For provider egress permit HTTPS to the configured cloud host. The cloud path needs no GPU or separately running local model.

Before announcing public AI access, deploy the existing application with valid free-tier credentials, verify HTTPS, sessions, CSRF and migration state, then use an explicitly authorized test account to send a non-sensitive prompt with personal context off. Confirm the reply is labeled with the actual provider and verify that rule-based mode works when cloud authorization is withdrawn. This milestone leaves public deployment and live cloud verification pending.
