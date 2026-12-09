import logging
from smtplib import SMTPException
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import logout
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import PasswordResetTokenGenerator, default_token_generator
from django.core.exceptions import ValidationError as PasswordError
from django.core.mail import send_mail
from django.db import transaction
from rest_framework import serializers
from rest_framework.response import Response

from core.api import PrivateResponseView
from core.rate_limit import consume_attempt
from core.records import StrictFieldsMixin

from .models import User
from .views import PublicAuthView, rate_limited

logger = logging.getLogger("stillskilled.security")
ACCEPTED = {"detail": "If the account is eligible, check your email for a link."}
INVALID = {"detail": "This link is invalid or has expired."}
DISABLED = {"detail": "Account email is unavailable."}


class VerificationToken(PasswordResetTokenGenerator):
    key_salt = "stillskilled.accounts.verify-email"

    def _make_hash_value(self, user, timestamp):
        return f"{user.pk}:{user.password}:{timestamp}:{user.email}:{user.verified_email}"


verification_token = VerificationToken()


class EmailInput(StrictFieldsMixin, serializers.Serializer):
    email = serializers.EmailField(max_length=254)

    def validate_email(self, value):
        return User.objects.normalize_email(value)


class TokenInput(StrictFieldsMixin, serializers.Serializer):
    account = serializers.UUIDField()
    token = serializers.CharField(max_length=128, trim_whitespace=False)


class ResetInput(TokenInput):
    password = serializers.CharField(max_length=128, trim_whitespace=False, write_only=True)


def data_for(form, request):
    serializer = form(data=request.data)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


def mail_link(user, action, generator, subject):
    if settings.ACCOUNT_EMAIL_ENABLED:
        fragment = urlencode({"account": user.pk, "token": generator.make_token(user)})
        link = f"{settings.ACCOUNT_FRONTEND_ORIGIN}/{action}#{fragment}"
        try:
            send_mail(
                subject,
                f"{link}\n\nThis link expires in one hour and can be used once.",
                settings.DEFAULT_FROM_EMAIL,
                [user.email],
            )
        except (SMTPException, OSError):
            logger.warning("account_email_delivery_failed")


class EmailStatusView(PrivateResponseView):
    authentication_classes = []
    permission_classes = []

    def get(self, request):
        return Response({"enabled": settings.ACCOUNT_EMAIL_ENABLED})


class VerifyRequestView(PrivateResponseView):
    def post(self, request):
        if not settings.ACCOUNT_EMAIL_ENABLED:
            return Response(DISABLED, status=503)
        if delay := consume_attempt("email_verify", str(request.user.pk), policy=(3, 3600)):
            return rate_limited(delay)
        logger.info("email_verification_requested")
        if not request.user.email_verified:
            mail_link(
                request.user, "verify-email", verification_token, "Verify your StillSkilled email"
            )
        return Response(ACCEPTED, status=202)


class RecoveryRequestView(PublicAuthView):
    def post(self, request):
        if not settings.ACCOUNT_EMAIL_ENABLED:
            return Response(DISABLED, status=503)
        if delay := consume_attempt(
            "password_recovery_ip", request.META.get("REMOTE_ADDR", "unknown"), policy=(12, 3600)
        ):
            return rate_limited(delay)
        email = data_for(EmailInput, request)["email"]
        logger.info("password_recovery_requested")
        if not consume_attempt("password_recovery_address", email, policy=(3, 3600)):
            user = User.objects.filter(
                email=email, is_active=True, is_staff=False, is_superuser=False
            ).first()
            if user and user.email_verified and user.has_usable_password():
                mail_link(
                    user,
                    "reset-password",
                    default_token_generator,
                    "Reset your StillSkilled password",
                )
        return Response(ACCEPTED, status=202)


class ConfirmEmailView(PublicAuthView):
    def post(self, request, *, reset=False):
        if not settings.ACCOUNT_EMAIL_ENABLED:
            return Response(DISABLED, status=503)
        if delay := consume_attempt(
            "account_email_confirm", request.META.get("REMOTE_ADDR", "unknown"), policy=(20, 900)
        ):
            return rate_limited(delay)
        data = data_for(ResetInput if reset else TokenInput, request)
        with transaction.atomic():
            user = (
                User.objects.select_for_update().filter(pk=data["account"], is_active=True).first()
            )
            if not user or not self.apply(user, data, reset):
                return Response(INVALID, status=400)
        if reset:
            if request.session.get("_auth_user_id") == str(user.pk):
                logout(request)
            logger.info("password_recovery_completed")
        else:
            logger.info("email_verification_completed")
        return Response(status=204)

    @staticmethod
    def apply(user, data, reset):
        if reset:
            if (
                user.is_staff
                or user.is_superuser
                or not user.email_verified
                or not user.has_usable_password()
            ):
                return False
            if not default_token_generator.check_token(user, data["token"]):
                return False
            try:
                validate_password(data["password"], user)
            except PasswordError as error:
                raise serializers.ValidationError({"password": error.messages}) from error
            user.set_password(data["password"])
            user.save(update_fields=["password"])
        else:
            if user.email_verified or not verification_token.check_token(user, data["token"]):
                return False
            user.verified_email = user.email
            user.save(update_fields=["verified_email"])
        return True
