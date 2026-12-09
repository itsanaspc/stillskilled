from django.urls import path

from . import views

urlpatterns = [
    path("status/", views.Status.as_view()),
    path("preferences/", views.Preferences.as_view()),
    path("conversations/", views.Conversations.as_view()),
    path("conversations/<uuid:conversation_id>/", views.ConversationDetail.as_view()),
    path("conversations/<uuid:conversation_id>/messages/", views.Messages.as_view()),
    path("conversations/<uuid:conversation_id>/retry/", views.Retry.as_view()),
    path(
        "conversations/<uuid:conversation_id>/messages/<uuid:turn_id>/reveal/",
        views.Reveal.as_view(),
    ),
]
