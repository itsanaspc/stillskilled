from django.conf import settings
from django.http import FileResponse, Http404
from django.urls import re_path
from django.views.decorators.http import require_safe

from core.api import private_response

from .urls import urlpatterns as application_patterns


@require_safe
def frontend(request):
    try:
        index = (settings.FRONTEND_DIST / "index.html").open("rb")
    except FileNotFoundError:
        raise Http404("The frontend build is unavailable.") from None
    return private_response(FileResponse(index, content_type="text/html; charset=utf-8"))


# Keep the public shell limited to actual browser routes.
segments = r"[A-Za-z0-9_-]+"
urlpatterns = [
    *application_patterns,
    re_path(
        r"^(?:login|register|forgot-password|verify-email|reset-password|dashboard|practice|learning|settings)?/?$",
        frontend,
    ),
    re_path(rf"^(?:skills|recalla)(?:/{segments})?/?$", frontend),
    re_path(r"^(?:analytics|passport)(?:/demo)?/?$", frontend),
    re_path(
        rf"^assessments(?:/(?:{segments}|attempts/{segments}(?:/result)?|adaptive/{segments}|demo/{segments}))?/?$",
        frontend,
    ),
    re_path(rf"^organisation(?:/{segments}(?:/{segments})?)?/?$", frontend),
]
