from django.urls import path, re_path

from . import views

PREFIX = "me/learning/"

urlpatterns = [
    path(PREFIX + "preferences/", views.PreferencesView.as_view()),
    path(PREFIX + "recommendations/", views.RecommendationsView.as_view()),
    path(PREFIX + "topic-evidence/", views.TopicEvidenceView.as_view()),
    path(PREFIX + "plans/", views.PlansView.as_view()),
    path(PREFIX + "plans/generate/", views.GenerateView.as_view()),
    path(PREFIX + "plans/<int:pk>/", views.PlanView.as_view()),
    re_path(
        r"^me/learning/items/(?P<pk>[0-9]{1,18})/(?P<action>start|complete|skip|reschedule|replace|feedback)/$",
        views.ItemView.as_view(),
    ),
    path(PREFIX + "feedback/reset/", views.FeedbackResetView.as_view()),
    path(PREFIX + "progress/", views.ProgressView.as_view()),
    path("learning/resources/", views.ResourceView.as_view()),
]
