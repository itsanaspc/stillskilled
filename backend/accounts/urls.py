from django.urls import path

from core.api import CsrfView

from .email_security import (
    ConfirmEmailView,
    EmailStatusView,
    RecoveryRequestView,
    VerifyRequestView,
)
from .views import LoginView, LogoutView, ProfileView, RegisterView

urlpatterns = [
    path("auth/csrf/", CsrfView.as_view(), name="csrf"),
    path("auth/account-email/", EmailStatusView.as_view()),
    path("auth/email-verification/request/", VerifyRequestView.as_view()),
    path("auth/email-verification/confirm/", ConfirmEmailView.as_view()),
    path("auth/password-recovery/request/", RecoveryRequestView.as_view()),
    path("auth/password-recovery/confirm/", ConfirmEmailView.as_view(), {"reset": True}),
    path("auth/register/", RegisterView.as_view(), name="register"),
    path("auth/login/", LoginView.as_view(), name="login"),
    path("auth/logout/", LogoutView.as_view(), name="logout"),
    path("me/", ProfileView.as_view(), name="me"),
]
