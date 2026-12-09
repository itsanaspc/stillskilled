import os
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

from recalla.configuration import load_environment

from .base import *  # noqa: F403
from .base import BASE_DIR, EMAIL_BACKEND, environment_list

load_dotenv(BASE_DIR / ".env", interpolate=False)
RECALLA = load_environment()


def required(name):
    value = os.getenv(name, "")
    if not value.strip():
        raise ImproperlyConfigured(f"Set {name} in backend/.env or the process environment.")
    return value


SECRET_KEY = required("DJANGO_SECRET_KEY")
if len(SECRET_KEY) < 50:
    raise ImproperlyConfigured("Set DJANGO_SECRET_KEY to at least 50 random characters.")

debug_value = os.getenv("DJANGO_DEBUG", "false").lower()
if debug_value not in {"true", "false", "1", "0"}:
    raise ImproperlyConfigured("Set DJANGO_DEBUG to true or false.")
DEBUG = debug_value in {"true", "1"}
ALLOWED_HOSTS = environment_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = environment_list("DJANGO_CSRF_TRUSTED_ORIGINS")
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SECURE_SSL_REDIRECT = not DEBUG
if os.getenv("DJANGO_TRUST_PROXY_HTTPS", "false").lower() in {"true", "1"}:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_HSTS_SECONDS = 0 if DEBUG else 31536000


def valid_origin(value, schemes):
    try:
        origin = urlsplit(value)
        return (
            origin.scheme in schemes
            and origin.hostname
            and not origin.username
            and not origin.password
            and not origin.path
            and not origin.query
            and not origin.fragment
            and not any(char.isspace() or char in "*\\@%" for char in value)
            and (origin.port is None or 1 <= origin.port <= 65535)
        )
    except ValueError:
        return False


email_mode = os.getenv("ACCOUNT_EMAIL_MODE", "disabled").strip().lower()
if email_mode not in {"disabled", "console", "smtp"}:
    raise ImproperlyConfigured("ACCOUNT_EMAIL_MODE must be disabled, console or smtp.")
ACCOUNT_EMAIL_ENABLED = email_mode != "disabled"
ACCOUNT_FRONTEND_ORIGIN = os.getenv("ACCOUNT_FRONTEND_ORIGIN", "").rstrip("/")
if ACCOUNT_EMAIL_ENABLED:
    if not valid_origin(ACCOUNT_FRONTEND_ORIGIN, {"http", "https"}):
        raise ImproperlyConfigured("Set ACCOUNT_FRONTEND_ORIGIN to the frontend origin.")
    DEFAULT_FROM_EMAIL = required("ACCOUNT_FROM_EMAIL")
if email_mode == "console":
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
elif email_mode == "smtp":
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_HOST = required("SMTP_HOST")
    smtp_port = os.getenv("SMTP_PORT", "587")
    if not smtp_port.isascii() or not smtp_port.isdecimal() or not 1 <= int(smtp_port) <= 65535:
        raise ImproperlyConfigured("Set SMTP_PORT to a valid TCP port.")
    EMAIL_PORT = int(smtp_port)
    EMAIL_HOST_USER = os.getenv("SMTP_USERNAME", "")
    EMAIL_HOST_PASSWORD = os.getenv("SMTP_PASSWORD", "")
    EMAIL_USE_TLS = True
    EMAIL_TIMEOUT = 5

db_port = os.getenv("DB_PORT", "5432")
if not db_port.isascii() or not db_port.isdecimal() or not 1 <= int(db_port) <= 65535:
    raise ImproperlyConfigured("Set DB_PORT to a valid TCP port.")
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("DB_NAME", "skillexpiry_db"),
        "USER": os.getenv("DB_USER", "skillexpiry_user"),
        "PASSWORD": required("DB_PASSWORD"),
        "HOST": os.getenv("DB_HOST", "localhost"),
        "PORT": db_port,
        "OPTIONS": {"connect_timeout": 5},
    }
}
