import os

from django.core.exceptions import ImproperlyConfigured

from recalla.configuration import load_environment

from .base import *  # noqa: F403
from .base import MIDDLEWARE as BASE_MIDDLEWARE
from .base import environment_list
from .frontend import *  # noqa: F403
from .production_database import required_environment, resolve_database

# Production reads process environment only.
SECRET_KEY = required_environment(os.environ, "DJANGO_SECRET_KEY")
if len(SECRET_KEY) < 50:
    raise ImproperlyConfigured("Set DJANGO_SECRET_KEY to at least 50 random characters.")

DEBUG = False
ALLOWED_HOSTS = environment_list("DJANGO_ALLOWED_HOSTS")
if not ALLOWED_HOSTS or any(
    host.startswith(".") or any(char.isspace() or char in "*/@?#\\%" for char in host)
    for host in ALLOWED_HOSTS
):
    raise ImproperlyConfigured("Set explicit production hostnames in DJANGO_ALLOWED_HOSTS.")

CSRF_TRUSTED_ORIGINS = environment_list("DJANGO_CSRF_TRUSTED_ORIGINS")
if any(
    origin not in {"https://" + host for host in ALLOWED_HOSTS} for origin in CSRF_TRUSTED_ORIGINS
):
    raise ImproperlyConfigured(
        "Production CSRF trusted origins must be exact HTTPS origins for allowed hosts."
    )

SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True
SECURE_REDIRECT_EXEMPT = [r"^api/v1/liveness/$"]
SECURE_HSTS_SECONDS = 31536000
if os.getenv("DJANGO_TRUST_PROXY_HTTPS", "false").lower() in {"true", "1"}:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

MIDDLEWARE = [
    BASE_MIDDLEWARE[0],
    "whitenoise.middleware.WhiteNoiseMiddleware",
    *BASE_MIDDLEWARE[1:],
]
ROOT_URLCONF = "config.release_urls"
DATABASES = {"default": resolve_database(os.environ)}
PUBLIC_REGISTRATION_ENABLED = False

if os.getenv("ACCOUNT_EMAIL_MODE", "disabled").strip().lower() != "disabled":
    raise ImproperlyConfigured("Account email is disabled for this controlled release.")

RECALLA = load_environment()
