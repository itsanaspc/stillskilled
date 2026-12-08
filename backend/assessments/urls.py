from django.urls import path

from . import views

urlpatterns = [
    path("assessments/", views.Catalogue.as_view()),
    path("assessments/<int:assessment_id>/", views.AssessmentDetail.as_view()),
    path("assessments/<int:assessment_id>/start/", views.StartAttempt.as_view()),
    path("me/assessment-attempts/", views.AttemptList.as_view()),
    path("me/assessment-attempts/<int:attempt_id>/", views.AttemptDetail.as_view()),
    path("me/assessment-attempts/<int:attempt_id>/responses/", views.Responses.as_view()),
    path("me/assessment-attempts/<int:attempt_id>/exposure/", views.Exposure.as_view()),
    path("me/assessment-attempts/<int:attempt_id>/submit/", views.Submit.as_view()),
    path("me/assessment-attempts/<int:attempt_id>/result/", views.Result.as_view()),
    path("me/skills/<int:track_id>/assessment-history/", views.History.as_view()),
    path("me/assessment-schedule/", views.ScheduleList.as_view()),
    path("me/assessment-schedule/<int:track_id>/", views.ScheduleDetail.as_view()),
    path("me/assessment-stats/", views.Statistics.as_view()),
]
