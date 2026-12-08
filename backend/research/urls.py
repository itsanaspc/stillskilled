from django.urls import path

from .views import ResearchConsent

urlpatterns = [path("me/research-consent/", ResearchConsent.as_view())]
