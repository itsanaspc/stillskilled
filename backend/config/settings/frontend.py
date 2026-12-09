import os
import re
from pathlib import Path

from .base import BASE_DIR

FRONTEND_DIST = Path(os.getenv("FRONTEND_DIST", BASE_DIR.parent / "dist-release"))
STATICFILES_DIRS = (
    [("frontend/assets", FRONTEND_DIST / "assets")] if (FRONTEND_DIST / "assets").is_dir() else []
)
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}


def immutable_asset(_path, url):
    return bool(re.fullmatch(r"/static/frontend/assets/[^/]+-[A-Za-z0-9_-]{8}\.[^/.]+", url))


WHITENOISE_IMMUTABLE_FILE_TEST = immutable_asset
