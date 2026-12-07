from django.urls import path

from .views import Dashboard, PracticeDetail, PracticeList, PracticeStats

urlpatterns = [
    path("me/practice-logs/", PracticeList.as_view(), name="practice-logs"),
    path("me/practice-logs/stats/", PracticeStats.as_view(), name="practice-stats"),
    path("me/practice-logs/<int:pk>/", PracticeDetail.as_view(), name="practice-detail"),
    path("me/dashboard/", Dashboard.as_view(), name="workspace-dashboard"),
]
