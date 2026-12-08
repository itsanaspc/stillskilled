from django.urls import path

from .experiments.views import AssessmentPrediction
from .views import ResearchConsent

urlpatterns = [
    path("me/research-consent/", ResearchConsent.as_view()),
    path("me/skills/<int:skill_id>/assessment-prediction/", AssessmentPrediction.as_view()),
]
