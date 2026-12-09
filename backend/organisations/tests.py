from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from assessments.models import Assessment
from assessments.workflows import start, submit
from learning.models import ActivityTemplate
from recalla.models import Conversation
from skills.models import UserSkill

from .models import AuditEvent, Invitation, Membership
from .services import token_hash


class OrganisationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_skill_catalogue", stdout=StringIO())
        call_command("seed_assessments", stdout=StringIO())
        cls.form = Assessment.objects.get(slug="python-data-review").versions.get(
            status="published"
        )
        users = get_user_model().objects
        cls.owner = users.create_user("owner@example.test", first_name="Owner")
        cls.guest = users.create_user("guest@example.test", first_name="Guest")
        cls.manager = users.create_user("manager@example.test", first_name="Manager")
        cls.other = users.create_user("other@example.test", first_name="=2+2")
        cls.guest_track = UserSkill.objects.create(user=cls.guest, skill=cls.form.assessment.skill)
        cls.other_track = UserSkill.objects.create(user=cls.other, skill=cls.form.assessment.skill)

    def request(self, user, method, path, body=None):
        client = APIClient(enforce_csrf_checks=True)
        if user:
            client.force_login(user)
        headers = {}
        if method != "get":
            headers["HTTP_X_CSRFTOKEN"] = client.get("/api/v1/auth/csrf/").json()["csrf_token"]
        return getattr(client, method)("/api/v1/" + path, body or {}, format="json", **headers)

    def ok(self, user, method, path, body=None, status=200):
        response = self.request(user, method, path, body)
        self.assertEqual(response.status_code, status, response.content)
        return response.json() if response.content else None

    def make_org(self, user=None, slug="test-org"):
        org = self.ok(
            user or self.owner,
            "post",
            "organisations/",
            {
                "name": "Engineering",
                "slug": slug,
                "kind": "company",
            },
            status=201,
        )
        return org, f"organisations/{org['id']}/"

    def invite(self, root, user, role="member", team=None):
        return self.ok(
            self.owner,
            "post",
            root + "invitations/",
            {
                "email": user.email,
                "role": role,
                "team": team,
            },
            status=201,
        )

    def add(self, root, user, role="member", team=None, *, activate=True):
        invite = self.invite(root, user, role, team)
        self.ok(user, "post", "organisations/accept/", {"token": invite["token"]}, status=201)
        member = Membership.objects.get(organisation_id=root.split("/")[1], user=user)
        if activate:
            self.ok(
                self.owner,
                "post",
                root + f"members/{member.pk}/activate/",
                {"identity_confirmed": True},
            )
        return member.pk

    def team(self, root, name="Platform"):
        return self.ok(self.owner, "post", root + "teams/", {"name": name}, status=201)["id"]

    def requirement(self, root, **overrides):
        payload = {
            "skill": self.form.assessment.skill_id,
            "difficulty": "beginner",
            "minimum_score": 70,
            "minimum_coverage": 100,
            "maximum_age_days": 90,
            "reassess_days": 14,
            "priority": "essential",
            **overrides,
        }
        return self.ok(self.owner, "post", root + "requirements/", payload, status=201)

    def result(self, user, track, *, age=0, count=3):
        when = timezone.now() - timedelta(days=age)
        with patch("assessments.workflows.timezone.now", return_value=when):
            attempt, _ = start(user, self.form, track.pk)
            answers = []
            for question in self.form.snapshot["questions"][:count]:
                answer = question["rule"]["expected"]
                answers.append(
                    {
                        "question_id": question["id"],
                        "answer": answer[0] if question["kind"] == "short" else answer,
                    }
                )
            return submit(user, attempt.pk, answers)

    def test_transactional_creation_csrf_and_multiple_workspaces(self):
        unauth = self.request(None, "get", "me/organisations/")
        self.assertEqual(unauth.status_code, 403)
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.owner)
        self.assertEqual(client.post("/api/v1/organisations/", {}, format="json").status_code, 403)
        first, root = self.make_org()
        second, _ = self.make_org(slug="second")
        rows = self.ok(self.owner, "get", "me/organisations/")["results"]
        self.assertEqual({row["id"] for row in rows}, {first["id"], second["id"]})
        self.assertEqual(Membership.objects.filter(role="owner", state="active").count(), 2)
        self.assertEqual(self.ok(self.owner, "get", root)["role"], "owner")
        self.ok(
            self.owner,
            "post",
            "organisations/",
            {"name": "Other", "slug": "TEST-ORG", "kind": "company"},
            status=400,
        )
        self.ok(self.owner, "patch", root, {"role": "owner"}, status=400)
        self.assertFalse(get_user_model().objects.get(pk=self.owner.pk).is_staff)

    def test_hash_email_binding_single_use_and_manual_activation(self):
        _, root = self.make_org()
        token = self.invite(root, self.guest)["token"]
        self.assertTrue(Invitation.objects.filter(token_hash=token_hash(token)).exists())
        self.assertNotIn(token, str(self.ok(self.owner, "get", root + "invitations/")))
        self.ok(self.other, "post", "organisations/accept/", {"token": token}, status=400)
        self.ok(self.guest, "post", "organisations/accept/", {"token": token}, status=201)
        self.ok(self.guest, "post", "organisations/accept/", {"token": token}, status=400)
        pending = self.ok(self.guest, "get", "me/organisations/")["results"][0]
        self.assertEqual(pending["state"], "pending")
        self.assertNotIn("description", pending)
        self.assertNotIn("manager_requirements", pending)
        self.ok(self.guest, "get", root, status=404)
        activate = root + f"members/{pending['member_id']}/activate/"
        self.ok(self.owner, "post", activate, {"identity_confirmed": False}, status=400)
        self.ok(self.owner, "post", activate, {"identity_confirmed": True})
        self.ok(self.guest, "get", root)

    def test_expired_and_revoked_replacement_and_rate_limit(self):
        _, root = self.make_org()
        first = self.invite(root, self.guest)
        Invitation.objects.filter(pk=first["id"]).update(expires_at=timezone.now())
        self.ok(self.guest, "post", "organisations/accept/", {"token": first["token"]}, status=400)
        second = self.invite(root, self.guest)
        self.ok(self.owner, "delete", root + f"invitations/{second['id']}/", status=204)
        self.ok(self.guest, "post", "organisations/accept/", {"token": second["token"]}, status=400)
        third = self.invite(root, self.guest)
        for _ in range(13):
            self.ok(self.guest, "post", "organisations/accept/", {"token": "x" * 43}, status=400)
        self.ok(self.guest, "post", "organisations/accept/", {"token": third["token"]}, status=429)

    def test_owner_and_platform_role_protection_with_archive(self):
        org, root = self.make_org()
        admin = self.add(root, self.guest, "admin")
        self.ok(self.guest, "delete", root + f"members/{org['member_id']}/", status=403)
        self.ok(self.guest, "post", root + "ownership/transfer/", {"member": admin}, status=403)
        self.ok(
            self.guest,
            "post",
            root + "invitations/",
            {"email": self.other.email, "role": "admin"},
            status=403,
        )
        self.ok(self.owner, "delete", root + f"members/{org['member_id']}/", status=403)
        self.ok(self.owner, "post", root + "ownership/transfer/", {"member": admin}, status=204)
        self.assertEqual(self.ok(self.guest, "get", root)["role"], "owner")
        self.assertEqual(self.ok(self.owner, "get", root)["role"], "admin")
        self.ok(self.guest, "post", root + "ownership/archive/", status=204)
        self.ok(self.owner, "get", root, status=404)
        self.assertIsNotNone(self.ok(self.guest, "get", root)["archived_at"])
        self.assertTrue(UserSkill.objects.filter(pk=self.guest_track.pk).exists())
        self.assertFalse(get_user_model().objects.get(pk=self.guest.pk).is_superuser)

    def test_cross_tenant_reads_writes_and_manager_team_scope(self):
        _, root = self.make_org()
        _, foreign = self.make_org(self.other, "other-workspace")
        team = self.team(root)
        other_team = self.team(root, "Payroll training")
        foreign_team = self.ok(
            self.other, "post", foreign + "teams/", {"name": "Foreign"}, status=201
        )["id"]
        manager = self.add(root, self.manager, "manager", team)
        guest = self.add(root, self.guest, team=other_team)
        for route in (
            "",
            "members/",
            "teams/",
            "requirements/",
            "assignments/",
            "dashboard/",
            "analytics/",
            "reports/",
        ):
            self.ok(self.other, "get", root + route, status=404)
        self.ok(self.other, "post", root + "reports/export/", status=404)
        self.ok(
            self.owner,
            "post",
            root + "invitations/",
            {"email": "new@example.test", "role": "member", "team": foreign_team},
            status=404,
        )
        self.ok(
            self.owner,
            "post",
            root + f"teams/{foreign_team}/members/",
            {"member": manager},
            status=404,
        )
        self.ok(self.manager, "get", root + f"teams/{other_team}/", status=404)
        self.ok(self.manager, "get", root + f"members/{guest}/", status=404)
        self.ok(self.manager, "get", root + f"reports/?team={other_team}", status=404)
        self.ok(self.guest, "get", root + f"reports/?member={manager}", status=404)
        self.ok(self.guest, "post", root + "reports/export/", status=403)
        self.ok(self.owner, "post", root + f"teams/{team}/members/", {"member": guest}, status=204)
        self.ok(self.owner, "post", root + f"teams/{team}/members/", {"member": guest}, status=204)
        self.assertEqual(self.ok(self.manager, "get", root + f"teams/{team}/members/")["count"], 2)
        self.ok(self.owner, "delete", root + f"teams/{team}/members/{guest}/", status=204)
        self.ok(self.manager, "get", root + f"members/{guest}/", status=404)

    def test_job_roles_and_requirement_revision(self):
        _, root = self.make_org()
        guest = self.add(root, self.guest)
        job = self.ok(self.owner, "post", root + "job-roles/", {"name": "Data analyst"}, status=201)
        self.ok(
            self.owner,
            "post",
            root + f"job-roles/{job['id']}/members/",
            {"member": guest},
            status=204,
        )
        req = self.requirement(root, job_role=job["id"])
        self.assertEqual(self.ok(self.guest, "get", root + "requirements/")["count"], 1)
        revision = {
            key: value
            for key, value in req["current"].items()
            if key not in ("number", "created_at")
        }
        revision["minimum_score"] = 80
        self.ok(self.owner, "patch", root + f"requirements/{req['id']}/", revision)
        history = self.ok(self.owner, "get", root + f"requirements/{req['id']}/versions/")[
            "results"
        ]
        self.assertEqual([item["minimum_score"] for item in history], [80, 70])
        self.ok(self.guest, "post", root + "teams/", {"name": "Forbidden"}, status=403)
        self.ok(self.owner, "delete", root + f"job-roles/{job['id']}/", status=204)
        self.assertEqual(self.ok(self.guest, "get", root + "requirements/")["count"], 0)

    def test_manager_requirement_policy(self):
        _, root = self.make_org()
        team = self.team(root)
        self.add(root, self.manager, "manager", team)
        req = self.requirement(root, team=team)
        revision = {
            key: value
            for key, value in req["current"].items()
            if key not in ("number", "created_at")
        }
        request = {**revision, "team": team, "skill": req["skill"]}
        self.ok(self.manager, "post", root + "requirements/", request, status=403)
        self.ok(self.owner, "patch", root, {"manager_requirements": True})
        self.ok(self.manager, "post", root + "requirements/", request, status=201)
        self.ok(self.manager, "post", root + "requirements/", {**request, "team": None}, status=403)

    def test_evaluation_withdrawal_and_private_recalla(self):
        _, root = self.make_org()
        guest = self.add(root, self.guest)
        self.requirement(root)
        record = self.result(self.guest, self.guest_track)
        private = Conversation.objects.create(user=self.guest, title="Private Recalla transcript")
        self.ok(self.owner, "get", f"me/recalla/conversations/{private.pk}/", status=404)
        report = root + f"reports/?member={guest}"
        row = self.ok(self.owner, "get", report)["results"][0]
        self.assertEqual(row["status"], "not_shared")
        self.assertNotIn("observed_score", row)
        self.ok(self.owner, "post", root + "evidence/", {"result": record.pk}, status=404)
        grant = self.ok(self.guest, "post", root + "evidence/", {"result": record.pk}, status=201)
        row = self.ok(self.owner, "get", report)["results"][0]
        self.assertEqual(row["status"], "met")
        self.assertEqual(row["observed_coverage"], 100)
        self.assertNotIn("Private Recalla", str(row))
        self.assertNotIn("answer", row)
        self.assertEqual(
            self.ok(self.owner, "get", root + "analytics/")["coverage"]["qualifying"], 1
        )
        self.ok(self.guest, "delete", root + f"evidence/{grant['id']}/", status=204)
        row = self.ok(self.owner, "get", report)["results"][0]
        self.assertEqual(row["status"], "not_shared")
        self.assertNotIn("observed_score", row)

    def test_outdated_and_insufficient_are_distinct_from_scores(self):
        _, root = self.make_org()
        guest = self.add(root, self.guest)
        other = self.add(root, self.other)
        self.requirement(root, maximum_age_days=10)
        old = self.result(self.guest, self.guest_track, age=15)
        sparse = self.result(self.other, self.other_track, count=1)
        self.ok(self.guest, "post", root + "evidence/", {"result": old.pk}, status=201)
        self.ok(self.other, "post", root + "evidence/", {"result": sparse.pk}, status=201)
        self.assertEqual(
            self.ok(self.owner, "get", root + f"reports/?member={guest}")["results"][0]["status"],
            "outdated",
        )
        row = self.ok(self.owner, "get", root + f"reports/?member={other}")["results"][0]
        self.assertEqual(row["status"], "insufficient")
        self.assertNotIn("observed_score", row)

    def test_assignment_completion_keeps_grading_and_self_reporting_distinct(self):
        _, root = self.make_org()
        guest = self.add(root, self.guest)
        req = self.requirement(root)
        data = {"member": guest, "requirement": req["id"]}
        base = root + "assignments/"
        review = self.ok(self.owner, "post", base, {**data, "kind": "review"}, status=201)
        exam = self.ok(
            self.owner,
            "post",
            base,
            {**data, "kind": "assessment", "assessment_version": self.form.pk},
            status=201,
        )
        self.ok(self.owner, "patch", base + f"{review['id']}/", status=404)
        self.ok(self.guest, "patch", base + f"{review['id']}/", status=204)
        self.ok(self.guest, "patch", base + f"{exam['id']}/", status=400)
        result = self.result(self.guest, self.guest_track)
        rows = self.ok(self.guest, "get", base)["results"]
        self.assertEqual({row["state"] for row in rows}, {"open", "self_reported"})
        grant = self.ok(self.guest, "post", root + "evidence/", {"result": result.pk}, status=201)
        rows = self.ok(self.guest, "get", base)["results"]
        self.assertEqual({row["state"] for row in rows}, {"graded", "self_reported"})
        self.assertEqual(rows[0]["link"], f"/assessments/{self.form.assessment_id}")
        self.ok(self.guest, "delete", root + f"evidence/{grant['id']}/", status=204)
        self.assertEqual(self.ok(self.guest, "get", base)["results"][0]["state"], "open")

    def test_reviewed_activity_details_are_available_to_assignee(self):
        call_command("seed_expanded_assessments", stdout=StringIO())
        call_command("seed_learning", stdout=StringIO())
        _, root = self.make_org()
        guest = self.add(root, self.guest)
        req = self.requirement(root)
        activity = ActivityTemplate.objects.filter(
            topic__skill_id=req["skill"],
            active=True,
            resource__active=True,
            resource__verification="verified",
        ).first()
        self.assertIsNotNone(activity)
        base = root + "assignments/"
        self.ok(
            self.owner,
            "post",
            base,
            {
                "member": guest,
                "requirement": req["id"],
                "kind": "practice",
                "activity": activity.pk,
            },
            status=201,
        )
        self.assertNotIn("instructions", self.ok(self.owner, "get", base)["results"][0])
        material = self.ok(self.guest, "get", base)["results"][0]
        self.assertEqual(material["instructions"], activity.instructions)
        self.assertEqual(material["resource_url"], activity.resource.url)
        self.assertEqual(material["state"], "open")

    def test_export_formula_safety_audit_and_membership_revocation(self):
        _, root = self.make_org()
        member = self.add(root, self.other)
        self.requirement(root)
        export = self.request(self.owner, "post", root + "reports/export/")
        self.assertEqual(export.status_code, 200, export.content)
        self.assertIn("'=2+2", export.content.decode())
        self.assertIn("no-store", export["Cache-Control"])
        self.assertIn("stillskilled-competency.csv", export["Content-Disposition"])
        self.assertTrue(
            AuditEvent.objects.filter(event="report_export_competency", actor=self.owner).exists()
        )
        self.ok(self.owner, "delete", root + f"members/{member}/", status=204)
        self.ok(self.other, "get", root + "analytics/", status=404)
        self.ok(self.other, "get", root + "reports/", status=404)
        self.assertTrue(UserSkill.objects.filter(pk=self.other_track.pk).exists())
