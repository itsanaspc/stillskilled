from secrets import token_urlsafe

from .base import *  # noqa: F403
from .frontend import *  # noqa: F403

# Build-time only. This settings profile does not connect to a database.
SECRET_KEY = token_urlsafe(64)
DATABASES = {"default": {"ENGINE": "django.db.backends.dummy"}}
