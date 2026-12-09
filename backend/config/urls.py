from django.contrib import admin
from django.urls import include, path

from core.api import LivenessView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/liveness/", LivenessView.as_view(), name="liveness"),
    path("api/v1/", include("accounts.urls")),
    path("api/v1/", include("skills.urls")),
    path("api/v1/", include("practice.urls")),
    path("api/v1/", include("assessments.urls")),
    path("api/v1/", include("retention.urls")),
    path("api/v1/", include("research.urls")),
    path("api/v1/", include("learning.urls")),
    path("api/v1/", include("organisations.urls")),
    path("api/v1/me/recalla/", include("recalla.urls")),
]
