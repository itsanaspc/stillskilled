import os
import secrets

# Explicitly select this module for isolated tests. Local PostgreSQL is never used here.
from .base import *  # noqa: F403
from .base import AUTH_RATE_LIMITS as BASE_AUTH_RATE_LIMITS

SECRET_KEY = secrets.token_urlsafe(64)
ALLOWED_HOSTS = ["testserver", "localhost", "127.0.0.1"]
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.getenv("SKILLEXPIRY_TEST_DB", ":memory:"),
    }
}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.PBKDF2PasswordHasher"]
if DATABASES["default"]["NAME"] != ":memory:":
    # File-based browser tests need to serialize the SQLite read-to-write transaction
    # for an expiring attempt. PostgreSQL uses per-attempt row locks.
    DATABASES["default"]["OPTIONS"] = {"transaction_mode": "IMMEDIATE"}
    # Browser scenarios share a loopback address, including invitation registration.
    # The in-memory backend suite exercises the normal registration limits.
    AUTH_RATE_LIMITS = {**BASE_AUTH_RATE_LIMITS, "register_ip": (40, 900)}
