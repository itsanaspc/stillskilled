import os
from pathlib import Path
from runpy import run_module
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured
from django.test import Client, SimpleTestCase, TestCase, override_settings

from config.settings.production_database import resolve_database

FIXTURE_DB = "postgresql://fixture:local-placeholder@ep-demo-pooler.example.test/workspace?sslmode=require&channel_binding=require"


class ProductionSettingsTests(SimpleTestCase):
    def test_missing_secrets_do_not_fall_back_to_dotenv(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(ImproperlyConfigured, "DJANGO_SECRET_KEY"):
                run_module("config.settings.production")
            os.environ.update(
                DJANGO_SECRET_KEY=token_urlsafe(60), DJANGO_ALLOWED_HOSTS="demo.example.test"
            )
            with self.assertRaisesRegex(ImproperlyConfigured, "DB_NAME"):
                run_module("config.settings.production")

    def test_secure_production_profile_and_database_url(self):
        env = {
            "DJANGO_SECRET_KEY": token_urlsafe(60),
            "DJANGO_ALLOWED_HOSTS": "demo.example.test",
            "DJANGO_CSRF_TRUSTED_ORIGINS": "https://demo.example.test",
            "DATABASE_URL": FIXTURE_DB,
            "DJANGO_DEBUG": "true",
            "DJANGO_TRUST_PROXY_HTTPS": "true",
        }
        with patch.dict(os.environ, env, clear=True):
            config = run_module("config.settings.production")
            self.assertFalse(config["DEBUG"])
            for setting in ("SESSION_COOKIE_SECURE", "CSRF_COOKIE_SECURE", "SECURE_SSL_REDIRECT"):
                self.assertTrue(config[setting])
            self.assertFalse(config["PUBLIC_REGISTRATION_ENABLED"])
            self.assertEqual(config["SECURE_PROXY_SSL_HEADER"], ("HTTP_X_FORWARDED_PROTO", "https"))
            os.environ["DJANGO_ALLOWED_HOSTS"] = "*"
            with self.assertRaisesRegex(ImproperlyConfigured, "explicit production hostnames"):
                run_module("config.settings.production")
            os.environ["DJANGO_ALLOWED_HOSTS"] = "demo.example.test"
            os.environ["DJANGO_CSRF_TRUSTED_ORIGINS"] = "http://demo.example.test"
            with self.assertRaisesRegex(ImproperlyConfigured, "exact HTTPS origins"):
                run_module("config.settings.production")

    def test_tls_and_connection_bounds_for_url_and_split_configuration(self):
        pooled = resolve_database({"DATABASE_URL": FIXTURE_DB})
        self.assertEqual(pooled["OPTIONS"]["sslmode"], "verify-full")
        self.assertEqual(pooled["OPTIONS"]["channel_binding"], "require")
        self.assertEqual(pooled["OPTIONS"]["connect_timeout"], 8)
        self.assertIsNone(pooled["OPTIONS"]["prepare_threshold"])
        self.assertTrue(pooled["DISABLE_SERVER_SIDE_CURSORS"])
        self.assertEqual(pooled["CONN_MAX_AGE"], 30)
        direct = resolve_database(
            {
                "DB_NAME": "workspace",
                "DB_USER": "fixture",
                "DB_HOST": "example.test",
                "DB_PASSWORD": "local-placeholder",
                "DB_PORT": "5433",
            }
        )
        self.assertEqual(direct["PORT"], 5433)
        self.assertFalse(direct["DISABLE_SERVER_SIDE_CURSORS"])
        with self.assertRaises(ImproperlyConfigured):
            resolve_database(
                {"DATABASE_URL": FIXTURE_DB.replace("sslmode=require", "sslmode=disable")}
            )


@override_settings(ROOT_URLCONF="config.release_urls")
class ReleaseRoutingTests(SimpleTestCase):
    def test_spa_paths_and_static_routes_remain_separate(self):
        with TemporaryDirectory() as temporary:
            directory = Path(temporary)
            (directory / "index.html").write_text('<div id="root"></div>', encoding="utf-8")
            static = directory / "static"
            static.mkdir()
            (static / "verified.js").write_text("const verified = true;", encoding="utf-8")
            from django.conf import settings

            middleware = [
                settings.MIDDLEWARE[0],
                "whitenoise.middleware.WhiteNoiseMiddleware",
                *settings.MIDDLEWARE[1:],
            ]
            with self.settings(FRONTEND_DIST=directory, STATIC_ROOT=static, MIDDLEWARE=middleware):
                client = Client()
                for url in (
                    "/",
                    "/settings",
                    "/assessments/attempts/12/result",
                    "/organisation/sample/reports",
                    "/recalla/chat",
                    "/reset-password",
                ):
                    response = client.get(url)
                    self.assertEqual(response.status_code, 200)
                    self.assertIn("no-store", response["Cache-Control"])
                    self.assertIn(b'id="root"', b"".join(response.streaming_content))
                self.assertEqual(client.get("/static/verified.js").status_code, 200)
                for url in (
                    "/static/missing.js",
                    "/assets/missing.css",
                    "/api/missing/",
                    "/health/missing",
                    "/backend/.env",
                    "/.qa/private.txt",
                ):
                    self.assertEqual(client.get(url).status_code, 404)
                self.assertEqual(client.get("/api/v1/liveness/").json(), {"status": "ok"})
                self.assertEqual(client.get("/admin/").status_code, 302)
                self.assertEqual(client.get("/api/v1/me/").status_code, 403)


@override_settings(PUBLIC_REGISTRATION_ENABLED=False)
class ClosedRegistrationTests(TestCase):
    def test_closed_registration_is_independent_of_account_existence_and_keeps_csrf(self):
        get_user_model().objects.create_user("existing@example.test")
        client = Client(enforce_csrf_checks=True)
        path = "/api/v1/auth/register/"
        missing_csrf = client.post(path, {}, content_type="application/json")
        self.assertEqual(missing_csrf.status_code, 403)
        csrf = client.get("/api/v1/auth/csrf/").json()["csrf_token"]
        results = []
        with self.assertNumQueries(0):
            for email in ("existing@example.test", "unknown@example.test"):
                response = client.post(
                    path, {"email": email}, content_type="application/json", HTTP_X_CSRFTOKEN=csrf
                )
                self.assertEqual(response.status_code, 403)
                results.append(response.json())
        self.assertEqual(results[0], results[1])
        self.assertEqual(results[0]["code"], "registration_closed")
