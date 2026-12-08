from django.urls import path

from . import views

urlpatterns = [
    path("me/retention/", views.Portfolio.as_view()),
    path("me/retention/summary/", views.Summary.as_view()),
    path("me/retention/recommendations/", views.Recommendations.as_view()),
    path("me/skills/<int:track_id>/retention/", views.Detail.as_view()),
    path("me/skills/<int:track_id>/retention/history/", views.History.as_view()),
    path("me/skills/<int:track_id>/retention/forecast/", views.Forecast.as_view()),
]
