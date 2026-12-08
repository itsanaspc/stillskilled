from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient

User = get_user_model()
PASSWORD = "Volcano!Bicycle!Cloud88"
REGISTRATION = {
    "email": "Demo.Person@EXAMPLE.COM",
    "first_name": "Demo",
    "last_name": "Person",
    "password": PASSWORD,
}


class AccountApiTests(TestCase):
    def setUp(self):
        self.client = APIClient(enforce_csrf_checks=True)

    def csrf(self):
        return self.client.get(reverse("csrf")).json()["csrf_token"]

    def post(self, route, payload=None, **headers):
        return self.client.post(
            reverse(route),
            data=payload or {},
            format="json",
            HTTP_X_CSRFTOKEN=self.csrf(),
            **headers,
        )

    def register(self, **overrides):
        return self.post("register", {**REGISTRATION, **overrides})

    def test_registration_creates_an_individual_with_hashed_password_and_session(self):
        response = self.register()
        self.assertEqual(response.status_code, 201)
        profile = response.json()
        self.assertEqual(profile["email"], "demo.person@example.com")
        self.assertEqual(profile["access_category"], "individual")
        self.assertEqual(profile["account_status"], "active")
        self.assertIsNotNone(profile["last_login"])
        self.assertNotIn("password", profile)
        user = User.objects.get()
        self.assertTrue(user.check_password(PASSWORD))
        self.assertFalse(user.is_staff or user.is_superuser)
        self.assertTrue(response.cookies["skillexpiry_session"]["httponly"])
        self.assertIn("no-store", response["Cache-Control"])

    def test_duplicate_registration_is_case_insensitive(self):
        self.assertEqual(self.register().status_code, 201)
        duplicate = self.register(email="DEMO.PERSON@example.com")
        self.assertEqual(duplicate.status_code, 409)
        self.assertEqual(duplicate.json()["code"], "email_unavailable")
        self.assertEqual(User.objects.count(), 1)

    def test_database_constraint_covers_writes_that_bypass_normalization(self):
        first = User.objects.create_user("test@example.com", PASSWORD)
        second = User.objects.create_user("other@example.com", PASSWORD)
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.filter(pk=second.pk).update(email=first.email.upper())

    def test_invalid_password_is_rejected(self):
        for password in ("short", "123456789012", "password1234"):
            with self.subTest(password=password):
                response = self.register(password=password)
                self.assertEqual(response.status_code, 400)
                self.assertIn("password", response.json())
        self.assertFalse(User.objects.exists())

    def test_login_restores_identity_from_session_cookie(self):
        user = User.objects.create_user("user@example.com", PASSWORD)
        original_token = self.csrf()
        login = self.client.post(
            reverse("login"),
            {"email": "USER@example.com", "password": PASSWORD},
            format="json",
            HTTP_X_CSRFTOKEN=original_token,
        )
        self.assertEqual(login.status_code, 200)
        session_cookie = login.cookies["skillexpiry_session"].value
        refreshed = APIClient(enforce_csrf_checks=True)
        refreshed.cookies["skillexpiry_session"] = session_cookie
        self.assertEqual(refreshed.get(reverse("me")).json()["id"], str(user.pk))
        stale = self.client.patch(
            reverse("me"), {"bio": "stale CSRF"}, format="json", HTTP_X_CSRFTOKEN=original_token
        )
        self.assertEqual(stale.json()["code"], "csrf_failed")

    def test_incorrect_unknown_and_inactive_login_share_an_error(self):
        User.objects.create_user("user@example.com", PASSWORD)
        User.objects.create_user("inactive@example.com", PASSWORD, is_active=False)
        failures = [
            self.post("login", {"email": email, "password": password})
            for email, password in (
                ("user@example.com", "invalid password"),
                ("missing@example.com", PASSWORD),
                ("inactive@example.com", PASSWORD),
            )
        ]
        self.assertEqual([item.status_code for item in failures], [401, 401, 401])
        self.assertEqual(failures[0].json(), failures[1].json())
        self.assertEqual(failures[1].json(), failures[2].json())

    def test_logout_invalidates_the_original_session(self):
        created = self.register()
        old_session = created.cookies["skillexpiry_session"].value
        response = self.post("logout")
        self.assertEqual(response.status_code, 204)
        old_client = APIClient()
        old_client.cookies["skillexpiry_session"] = old_session
        self.assertEqual(old_client.get(reverse("me")).status_code, 403)
        self.assertEqual(self.client.get(reverse("me")).json()["code"], "not_authenticated")

    def test_unauthorized_profile_and_logout(self):
        response = self.client.get(reverse("me"))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "not_authenticated")
        response = self.client.patch(
            reverse("me"), {"bio": "text"}, format="json", HTTP_X_CSRFTOKEN=self.csrf()
        )
        self.assertEqual(response.json()["code"], "not_authenticated")
        self.assertEqual(self.post("logout").status_code, 403)

    def test_profile_patch_is_persisted_and_partially_updates_own_account(self):
        self.register()
        other = User.objects.create_user("other@example.com", PASSWORD)
        response = self.client.patch(
            reverse("me"),
            {"job_title": "Engineer", "bio": "Sample"},
            format="json",
            HTTP_X_CSRFTOKEN=self.csrf(),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["first_name"], "Demo")
        self.assertEqual(self.client.get(reverse("me")).json()["job_title"], "Engineer")
        other.refresh_from_db()
        self.assertEqual(other.job_title, "")
        invalid = self.client.patch(
            reverse("me"), {"bio": "x" * 601}, format="json", HTTP_X_CSRFTOKEN=self.csrf()
        )
        self.assertEqual(invalid.status_code, 400)

    def test_public_registration_and_patch_reject_privilege_fields(self):
        response = self.register(is_staff=True, access_category="platform_administrator")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(User.objects.exists())
        self.register()
        for field in (
            "email",
            "id",
            "is_active",
            "is_staff",
            "is_superuser",
            "groups",
            "user_permissions",
            "access_category",
        ):
            with self.subTest(field=field):
                response = self.client.patch(
                    reverse("me"),
                    {field: True, "bio": "Must not save"},
                    format="json",
                    HTTP_X_CSRFTOKEN=self.csrf(),
                )
                self.assertEqual(response.status_code, 400)
        account = User.objects.get()
        self.assertFalse(account.is_staff or account.is_superuser)
        self.assertEqual(account.bio, "")

    def test_csrf_is_enforced_on_anonymous_and_authenticated_mutations(self):
        for route in ("register", "login"):
            with self.subTest(route=route):
                response = self.client.post(reverse(route), REGISTRATION, format="json")
                self.assertEqual(response.status_code, 403)
                self.assertEqual(response.json()["code"], "csrf_failed")
        cross_origin = self.post("register", REGISTRATION, HTTP_ORIGIN="https://other.example")
        self.assertEqual(cross_origin.json()["code"], "csrf_failed")
        self.assertEqual(self.register().status_code, 201)
        self.assertEqual(self.client.post(reverse("logout")).json()["code"], "csrf_failed")
        self.assertEqual(
            self.client.patch(reverse("me"), {"bio": "blocked"}, format="json").json()["code"],
            "csrf_failed",
        )

    @override_settings(
        AUTH_RATE_LIMITS={"register_ip": (1, 900), "login_ip": (5, 900), "login_identity": (2, 900)}
    )
    def test_fixed_windows_enforce_login_and_registration_limits(self):
        self.assertEqual(self.register().status_code, 201)
        registration = self.post(
            "register",
            {**REGISTRATION, "email": "other@example.com"},
            HTTP_X_FORWARDED_FOR="127.0.0.5",
        )
        self.assertEqual(registration.status_code, 429)
        self.assertGreater(int(registration["Retry-After"]), 0)
        for address in ("127.0.0.2", "127.0.0.3"):
            self.assertEqual(
                self.post(
                    "login",
                    {"email": "DEMO.PERSON@example.com", "password": "incorrect"},
                    REMOTE_ADDR=address,
                ).status_code,
                401,
            )
        blocked = self.post(
            "login",
            {"email": "demo.person@example.com", "password": PASSWORD},
            REMOTE_ADDR="127.0.0.4",
        )
        self.assertEqual(blocked.status_code, 429)
        self.assertEqual(blocked.json()["code"], "rate_limited")

    def test_admin_access_requires_an_authorized_platform_user(self):
        self.register()
        self.assertEqual(self.client.get("/admin/accounts/user/").status_code, 302)
        staff = User.objects.create_user("staff@example.com", PASSWORD)
        User.objects.filter(pk=staff.pk).update(is_staff=True)
        staff.refresh_from_db()
        self.client.force_login(staff)
        self.assertEqual(self.client.get("/admin/accounts/user/").status_code, 302)
        administrator = User.objects.create_superuser("operator@example.com", PASSWORD)
        self.client.force_login(administrator)
        index = self.client.get("/admin/")
        for label in (
            "StillSkilled administration",
            "StillSkilled admin",
            "StillSkilled site management",
        ):
            self.assertContains(index, label)
        self.assertEqual(self.client.get("/admin/accounts/user/").status_code, 200)
        self.assertEqual(self.client.get("/admin/accounts/user/add/").status_code, 200)

    def test_liveness_does_not_require_authentication(self):
        response = self.client.get(reverse("liveness"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})
