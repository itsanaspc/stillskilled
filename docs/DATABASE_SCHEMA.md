# Database schema

The development application uses `skillexpiry_user` on `skillexpiry_db` at `localhost:5432`. The connection role is distinct from a Django platform administrator.

## Initial schema

| Table | Fields and constraints |
| --- | --- |
| `accounts_user` | UUID primary key, normalized unique email, first and last names, optional job title, company and bio, password hash, account status flags, registration timestamp and last login |
| `accounts_user_groups`, `accounts_user_user_permissions` | Django's group and direct permission relations |
| `core_authattemptwindow` | HMAC key primary key, indexed window expiration, non-negative attempt counter |
| `django_session` | Expiring server-managed sessions |
| Django framework tables | Migration history, permissions, content types and administrator action logs |

The application lowercases and trims emails. A functional unique index on `LOWER(email)` enforces case-insensitive uniqueness even on writes that bypass the model's save method. The initial accounts migration establishes the custom user before dependent migrations use it. Organisation membership is a future relation, so organisation privileges have no global assignment field on the user.

## PostgreSQL verification

Run these commands from the backend directory with the Conda environment active and credentials configured.

```powershell
python manage.py verify_database
python manage.py migrate
python manage.py verify_database --require-schema
python manage.py showmigrations
python manage.py makemigrations --check --dry-run
```

The verification command checks the dedicated database, role, non-superuser status, listener port, schema permissions and, when requested, user indexes. Migrations create the application tables and indexes in the existing schema. Expired authentication counters can be removed with `python manage.py prune_auth_windows`. Django provides `python manage.py clearsessions` for expired sessions.
