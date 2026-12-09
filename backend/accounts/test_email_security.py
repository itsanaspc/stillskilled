from datetime import timedelta
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from .models import User

ROOT = "/api/v1/"
PASSWORD = "Frosty!Walnut!Feather29"


@override_settings(
    ACCOUNT_EMAIL_ENABLED=True,
    ACCOUNT_FRONTEND_ORIGIN="https://stillskilled.example",
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
)
class AccountEmailTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("email-fixture@example.test", password=PASSWORD)
        self.client = APIClient(enforce_csrf_checks=True)

    def post(self, path, data, *, client=None):
        client = client or self.client
        csrf = client.get(ROOT + "auth/csrf/").json()["csrf_token"]
        return client.post(ROOT + path, data, format="json", HTTP_X_CSRFTOKEN=csrf)

    def emailed_link(self):
        url = urlsplit(mail.outbox[-1].body.splitlines()[0])
        self.assertEqual(url.hostname, "stillskilled.example")
        self.assertFalse(url.query)
        return {key: value[0] for key, value in parse_qs(url.fragment).items()}

    def test_verification_is_single_use_email_bound_and_private(self):
        self.assertFalse(self.user.email_verified)
        self.client.force_login(self.user)
        request = "auth/email-verification/request/"
        self.assertEqual(self.client.post(ROOT + request, {}, format="json").status_code, 403)
        response = self.post(request, {})
        self.assertEqual(response.status_code, 202)
        link = self.emailed_link()
        self.assertNotIn(link["token"], response.content.decode())
        confirm = "auth/email-verification/confirm/"
        self.assertEqual(self.post(confirm, link).status_code, 204)
        self.assertTrue(self.client.get(ROOT + "me/").json()["email_verified"])
        self.assertEqual(self.post(confirm, link).status_code, 400)
        self.user.refresh_from_db()
        self.user.email = "changed-email@example.test"
        self.user.save(update_fields=["email"])
        self.user.refresh_from_db()
        self.assertFalse(self.user.email_verified)
        self.assertEqual(self.user.verified_email, "")

    def test_recovery_responses_are_generic_and_reset_invalidates_sessions(self):
        request = "auth/password-recovery/request/"
        body = {"email": self.user.email}
        existing = self.post(request, body)
        missing = self.post(request, {"email": "absent@example.test"})
        self.assertEqual(existing.status_code, 202)
        self.assertEqual(existing.json(), missing.json())
        self.assertEqual(len(mail.outbox), 0)
        self.user.verified_email = self.user.email
        self.user.save(update_fields=["verified_email"])
        other_session = APIClient()
        other_session.force_login(self.user)
        self.assertEqual(self.post(request, body).status_code, 202)
        token = self.emailed_link()
        confirm = "auth/password-recovery/confirm/"
        self.assertEqual(self.post(confirm, {**token, "password": "123"}).status_code, 400)
        new_password = "Mint!Hawthorn!Dreamer83"
        self.assertEqual(self.post(confirm, {**token, "password": new_password}).status_code, 204)
        self.assertEqual(other_session.get(ROOT + "me/").status_code, 403)
        self.assertEqual(self.post(confirm, {**token, "password": new_password}).status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(new_password))

    def test_recovery_expiry_and_address_throttles(self):
        self.user.verified_email = self.user.email
        self.user.save(update_fields=["verified_email"])
        with patch.object(
            default_token_generator,
            "_now",
            return_value=default_token_generator._now() - timedelta(hours=2),
        ):
            expired = default_token_generator.make_token(self.user)
        response = self.post(
            "auth/password-recovery/confirm/",
            {
                "account": str(self.user.pk),
                "token": expired,
                "password": PASSWORD,
            },
        )
        self.assertEqual(response.status_code, 400)
        for _ in range(4):
            self.assertEqual(
                self.post(
                    "auth/password-recovery/request/", {"email": self.user.email}
                ).status_code,
                202,
            )
        self.assertEqual(len(mail.outbox), 3)

    @override_settings(ACCOUNT_EMAIL_ENABLED=False)
    def test_disabled_email_and_bounded_api_bodies(self):
        response = self.post("auth/password-recovery/request/", {"email": self.user.email})
        self.assertEqual(response.status_code, 503)
        self.assertFalse(self.client.get(ROOT + "auth/account-email/").json()["enabled"])
        response = self.post("auth/login/", {"email": self.user.email, "password": "a" * 65536})
        self.assertEqual(response.status_code, 413)
        self.assertIn("no-store", response["Cache-Control"])
