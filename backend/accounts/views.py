import logging

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.db import IntegrityError, transaction
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from core.api import PrivateResponseView
from core.rate_limit import consume_attempt

from .models import User
from .serializers import CredentialsSerializer, ProfileSerializer, RegistrationSerializer


def rate_limited(seconds):
    return Response(
        {"code": "rate_limited", "detail": "Too many attempts. Try again later."},
        status=status.HTTP_429_TOO_MANY_REQUESTS,
        headers={"Retry-After": str(seconds)},
    )


def email_unavailable():
    return Response(
        {"code": "email_unavailable", "detail": "An account could not be created with this email."},
        status=status.HTTP_409_CONFLICT,
    )


@method_decorator(csrf_protect, name="dispatch")
class PublicAuthView(PrivateResponseView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def ip_delay(self, request):
        return consume_attempt(self.rate_scope, request.META.get("REMOTE_ADDR", "unknown"))


class RegisterView(PublicAuthView):
    rate_scope = "register_ip"

    def post(self, request):
        if not settings.PUBLIC_REGISTRATION_ENABLED:
            return Response(
                {
                    "code": "registration_closed",
                    "detail": "Registration is closed for the controlled demo.",
                },
                status=status.HTTP_403_FORBIDDEN,
            )
        if delay := self.ip_delay(request):
            return rate_limited(delay)
        serializer = RegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        try:
            with transaction.atomic():
                user = User.objects.create_user(**serializer.validated_data)
        except IntegrityError:
            if User.objects.filter(email__iexact=email).exists():
                return email_unavailable()
            raise
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        return Response(ProfileSerializer(user).data, status=status.HTTP_201_CREATED)


class LoginView(PublicAuthView):
    rate_scope = "login_ip"

    def post(self, request):
        if delay := self.ip_delay(request):
            return rate_limited(delay)
        serializer = CredentialsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        if delay := consume_attempt("login_identity", email):
            return rate_limited(delay)
        user = authenticate(request, **serializer.validated_data)
        if user is None:
            logging.getLogger("stillskilled.security").info("authentication_failed")
            return Response(
                {"code": "invalid_credentials", "detail": "The email or password is incorrect."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        login(request, user)
        return Response(ProfileSerializer(user).data)


@method_decorator(csrf_protect, name="dispatch")
class LogoutView(PrivateResponseView):
    def post(self, request):
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


@method_decorator(csrf_protect, name="dispatch")
class ProfileView(PrivateResponseView):
    def get(self, request):
        return Response(ProfileSerializer(request.user).data)

    def patch(self, request):
        serializer = ProfileSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        if serializer.validated_data:
            for field, value in serializer.validated_data.items():
                setattr(request.user, field, value)
            request.user.save(update_fields=serializer.validated_data.keys())
        return Response(serializer.data)
