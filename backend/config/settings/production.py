from django.core.exceptions import ImproperlyConfigured

from .local import *  # noqa: F403
from .local import (
    ACCOUNT_EMAIL_ENABLED,
    ACCOUNT_FRONTEND_ORIGIN,
    ALLOWED_HOSTS,
    CSRF_TRUSTED_ORIGINS,
    EMAIL_BACKEND,
    valid_origin,
)

DEBUG = False
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 31536000

if not ALLOWED_HOSTS or any(
    host.startswith(".") or "*" in host or any(char in host for char in "/@?#")
    for host in ALLOWED_HOSTS
):
    raise ImproperlyConfigured("Set explicit production hostnames in DJANGO_ALLOWED_HOSTS.")

if any(not valid_origin(origin, {"https"}) for origin in CSRF_TRUSTED_ORIGINS):
    raise ImproperlyConfigured("Production CSRF trusted origins must be explicit HTTPS origins.")

if ACCOUNT_EMAIL_ENABLED and (
    EMAIL_BACKEND != "django.core.mail.backends.smtp.EmailBackend"
    or not valid_origin(ACCOUNT_FRONTEND_ORIGIN, {"https"})
):
    raise ImproperlyConfigured(
        "Production account email requires TLS SMTP and an HTTPS frontend origin."
    )
