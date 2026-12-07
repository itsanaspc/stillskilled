from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import CompetencyEvidence, Skill, SkillCategory, UserSkill

ROOT = "/api/v1/"


class WorkspaceSkillTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user = get_user_model()
        cls.owner = user.objects.create_user("skills-owner@example.com")
        cls.other = user.objects.create_user("skills-other@example.com")
        cls.category = SkillCategory.objects.create(name="Programming", slug="programming")
        cls.networks = SkillCategory.objects.create(name="Networking", slug="networking")
        cls.python = Skill.objects.create(
            name="Python", category=cls.category, source=Skill.Source.SYSTEM
        )
        cls.http = Skill.objects.create(
            name="HTTP", category=cls.networks, source=Skill.Source.SYSTEM
        )
        cls.secret = Skill.objects.create(
            name="Personal Lua", owner=cls.other, category=cls.category, source=Skill.Source.PRIVATE
        )

    def setUp(self):
        self.client = APIClient(enforce_csrf_checks=True)
        self.client.force_login(self.owner)

    def write(self, method, path, data=None):
        csrf = self.client.get(ROOT + "auth/csrf/").json()["csrf_token"]
        return getattr(self.client, method)(
            ROOT + path, data or {}, format="json", HTTP_X_CSRFTOKEN=csrf
        )

    def test_catalogue_scopes_private_skills_and_paginates(self):
        catalogue = self.client.get(ROOT + "skills/?page_size=1").json()
        self.assertEqual(catalogue["count"], 2)
        self.assertEqual(len(catalogue["results"]), 1)
        self.assertIsNotNone(catalogue["next"])
        self.assertEqual(
            self.client.get(ROOT + "skills/?q=PYTH").json()["results"][0]["id"], self.python.pk
        )
        self.assertEqual(self.client.get(ROOT + "skills/?q=Personal").json()["count"], 0)
        self.assertEqual(self.client.get(ROOT + "skill-categories/").json()["count"], 2)

    def test_category_filter_and_disabled_catalogue(self):
        matching = self.client.get(ROOT + "skills/?category=networking").json()
        self.assertEqual([row["name"] for row in matching["results"]], ["HTTP"])
        self.networks.is_active = False
        self.networks.save(update_fields=("is_active",))
        self.assertEqual(self.client.get(ROOT + "skills/?category=networking").json()["count"], 0)
        self.assertEqual(self.write("post", "me/skills/", {"skill": self.http.pk}).status_code, 400)

    def test_custom_creation_is_private_and_tracks_atomically(self):
        payload = {
            "name": "  Custom   Tool  ",
            "category": self.category.pk,
            "description": "Personal practice",
        }
        response = self.write("post", "skills/custom/", payload)
        self.assertEqual(response.status_code, 201)
        value = response.json()
        self.assertEqual(value["skill"]["name"], "Custom Tool")
        self.assertEqual(value["skill"]["source"], "private")
        tracked = UserSkill.objects.select_related("skill").get(pk=value["id"])
        self.assertEqual(tracked.user, self.owner)
        self.assertEqual(tracked.skill.owner, self.owner)
        self.assertEqual(self.client.get(ROOT + "skills/?source=private").json()["count"], 1)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(ROOT + "skills/?q=Custom").json()["count"], 0)

    def test_normalized_duplicates_and_scope_constraint(self):
        fields = {"category": self.category.pk}
        self.assertEqual(
            self.write("post", "skills/custom/", {"name": "Ｔｅｓｔ Tool", **fields}).status_code,
            201,
        )
        self.assertEqual(
            self.write("post", "skills/custom/", {"name": "TEST   tool", **fields}).status_code, 409
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            Skill.objects.create(
                name=" PYTHON ", category=self.category, source=Skill.Source.SYSTEM
            )
        with self.assertRaises(IntegrityError), transaction.atomic():
            Skill.objects.create(
                name="Ownerless", category=self.category, source=Skill.Source.PRIVATE
            )
        self.client.force_login(self.other)
        self.assertEqual(
            self.write("post", "skills/custom/", {"name": "test tool", **fields}).status_code, 201
        )

    def test_only_owner_can_update_private_catalogue_data(self):
        owned = Skill.objects.create(
            name="Mine", owner=self.owner, category=self.category, source=Skill.Source.PRIVATE
        )
        result = self.write("patch", f"skills/custom/{owned.pk}/", {"name": "Renamed"})
        self.assertEqual(result.json()["name"], "Renamed")
        self.assertEqual(
            self.write("patch", f"skills/custom/{self.secret.pk}/", {"name": "Other"}).status_code,
            404,
        )
        self.assertEqual(
            self.write("patch", f"skills/custom/{self.python.pk}/", {"name": "Other"}).status_code,
            404,
        )
        self.assertEqual(
            self.write(
                "patch", f"skills/custom/{owned.pk}/", {"owner": str(self.other.pk)}
            ).status_code,
            400,
        )

    def test_portfolio_tracks_and_updates_only_editable_fields(self):
        self.assertEqual(self.client.get(ROOT + "me/skills/").json()["count"], 0)
        track = self.write("post", "me/skills/", {"skill": self.python.pk, "proficiency": 2})
        self.assertEqual(track.status_code, 201)
        self.assertEqual(
            self.write("post", "me/skills/", {"skill": self.python.pk}).status_code, 409
        )
        route = f"me/skills/{track.json()['id']}/"
        edited = self.write(
            "patch", route, {"proficiency": 4, "objective": "Write a CLI", "priority": "high"}
        )
        self.assertEqual(edited.json()["objective"], "Write a CLI")
        self.assertEqual(edited.json()["proficiency"], 4)
        self.assertEqual(self.write("patch", route, {"proficiency": 6}).status_code, 400)
        self.assertEqual(
            self.write("patch", route, {"is_archived": True, "skill": self.http.pk}).status_code,
            400,
        )
        self.assertEqual(
            self.write(
                "post", "me/skills/", {"skill": self.http.pk, "user": str(self.other.pk)}
            ).status_code,
            400,
        )

    def test_archive_restore_retains_track_and_is_idempotent(self):
        tracked = UserSkill.objects.create(user=self.owner, skill=self.python)
        route = f"me/skills/{tracked.pk}/"
        self.assertTrue(self.write("post", route + "archive/").json()["is_archived"])
        self.assertTrue(self.write("post", route + "archive/").json()["is_archived"])
        self.assertEqual(self.client.get(ROOT + "me/skills/").json()["count"], 0)
        self.assertEqual(self.client.get(ROOT + "me/skills/?status=archived").json()["count"], 1)
        self.assertEqual(
            self.write("post", "me/skills/", {"skill": self.python.pk}).status_code, 409
        )
        self.assertFalse(self.write("post", route + "restore/").json()["is_archived"])
        self.assertEqual(
            self.client.get(ROOT + "me/skills/").json()["results"][0]["id"], tracked.pk
        )

    def test_foreign_portfolio_and_evidence_routes_return_404(self):
        foreign = UserSkill.objects.create(user=self.other, skill=self.secret)
        route = f"me/skills/{foreign.pk}/"
        self.assertEqual(self.client.get(ROOT + route).status_code, 404)
        self.assertEqual(self.client.get(ROOT + route + "evidence/").status_code, 404)
        self.assertEqual(self.write("patch", route, {"proficiency": 5}).status_code, 404)
        self.assertEqual(self.write("post", route + "archive/").status_code, 404)
        self.assertEqual(self.write("post", route + "restore/").status_code, 404)
        self.assertEqual(self.write("post", route + "evidence/").status_code, 404)
        self.assertEqual(
            self.write("post", "me/skills/", {"skill": self.secret.pk}).status_code, 400
        )

    def test_evidence_provenance_and_measurement_are_strict(self):
        tracked = UserSkill.objects.create(user=self.owner, skill=self.python, proficiency=2)
        route = f"me/skills/{tracked.pk}/evidence/"
        payload = {
            "value": 4,
            "measured_at": timezone.now().isoformat(),
            "notes": "Self observations",
        }
        self.assertEqual(
            self.write("post", route, {**payload, "source": "assessment"}).status_code, 400
        )
        self.assertEqual(self.write("post", route, {**payload, "value": 100}).status_code, 400)
        self.assertEqual(
            self.write(
                "post", route, {**payload, "measured_at": "2020-05-01T10:00:00"}
            ).status_code,
            400,
        )
        entry = self.write("post", route, payload)
        self.assertEqual(entry.status_code, 201)
        self.assertEqual(entry.json()["source"], "self_reported")
        self.assertEqual(self.client.get(ROOT + route).json()["count"], 1)
        self.assertFalse(self.client.get(ROOT + "me/dashboard/").json()["has_assessment_evidence"])
        tracked.refresh_from_db()
        self.assertEqual(tracked.proficiency, 2)
        self.assertEqual(self.write("patch", route, {"source": "assessment"}).status_code, 405)
        with self.assertRaises(IntegrityError), transaction.atomic():
            CompetencyEvidence.objects.create(
                user_skill=tracked, source="self_reported", value=99, measured_at=timezone.now()
            )

    def test_auth_and_csrf(self):
        self.assertEqual(
            self.client.post(
                ROOT + "me/skills/", {"skill": self.python.pk}, format="json"
            ).status_code,
            403,
        )
        anonymous = APIClient()
        for path in ("skills/", "skill-categories/", "me/skills/", "me/dashboard/"):
            self.assertEqual(anonymous.get(ROOT + path).status_code, 403)

    def test_platform_admin_catalogue_excludes_private_entries_and_evidence_cannot_be_added(self):
        platform = get_user_model().objects.create_superuser("catalogue-admin@example.com")
        self.client.force_login(platform)
        catalogue = self.client.get("/admin/skills/skill/")
        self.assertContains(catalogue, "Python")
        self.assertNotContains(catalogue, "Personal Lua")
        self.assertEqual(self.client.get("/admin/skills/competencyevidence/add/").status_code, 403)

    def test_seed_is_idempotent_and_leaves_existing_catalogue_and_portfolios_alone(self):
        output = StringIO()
        call_command("seed_skill_catalogue", stdout=output)
        size = Skill.objects.filter(source=Skill.Source.SYSTEM).count()
        call_command("seed_skill_catalogue", stdout=output)
        self.assertIn("Created 0 categories and 0 skills", output.getvalue())
        self.assertEqual(Skill.objects.filter(source=Skill.Source.SYSTEM).count(), size)
        self.assertFalse(UserSkill.objects.exists())
