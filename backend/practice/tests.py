from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from skills.models import Skill, SkillCategory, UserSkill

from .models import PracticeLog


class PracticeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        model = get_user_model()
        cls.owner = model.objects.create_user("practice-owner@example.com")
        cls.other = model.objects.create_user("practice-other@example.com")
        category = SkillCategory.objects.create(name="Programming", slug="programming")
        skill = Skill.objects.create(name="Python", category=category, source=Skill.Source.SYSTEM)
        second = Skill.objects.create(name="Go", category=category, source=Skill.Source.SYSTEM)
        cls.tracked = UserSkill.objects.create(user=cls.owner, skill=skill, proficiency=3)
        cls.unpractised = UserSkill.objects.create(user=cls.owner, skill=second)
        cls.foreign = UserSkill.objects.create(user=cls.other, skill=skill)

    def setUp(self):
        self.client = APIClient(enforce_csrf_checks=True)
        self.client.force_login(self.owner)
        self.practice = "/api/v1/me/practice-logs/"

    def write(self, method, path, data=None):
        token = self.client.get("/api/v1/auth/csrf/").json()["csrf_token"]
        return getattr(self.client, method)(path, data or {}, format="json", HTTP_X_CSRFTOKEN=token)

    def data(self, **changes):
        return {
            "user_skill": self.tracked.pk,
            "practised_at": (timezone.now() - timedelta(minutes=1)).isoformat(),
            "duration_minutes": 25,
            "activity_type": "exercise",
            **changes,
        }

    def test_create_retrieve_edit_delete_and_derived_last_practice(self):
        first = self.write("post", self.practice, self.data(notes="Reviewed basics", confidence=4))
        self.assertEqual(first.status_code, 201)
        entry = first.json()
        path = self.practice + f"{entry['id']}/"
        self.assertEqual(self.client.get(path).json()["confidence"], 4)
        recorded = timezone.now() - timedelta(days=3)
        modified = self.write(
            "patch", path, {"duration_minutes": 45, "practised_at": recorded.isoformat()}
        )
        self.assertEqual(modified.status_code, 200)
        tracked_path = f"/api/v1/me/skills/{self.tracked.pk}/"
        tracked = self.client.get(tracked_path).json()
        self.assertEqual(tracked["practice_minutes"], 45)
        self.assertEqual(tracked["days_since_practice"], 3)
        self.assertEqual(self.write("delete", path).status_code, 204)
        self.assertIsNone(self.client.get(tracked_path).json()["last_practised_at"])
        self.assertEqual(self.client.get(self.practice).json()["count"], 0)

    def test_future_and_invalid_durations_and_ratings_are_rejected(self):
        invalid = (
            {"duration_minutes": 0},
            {"duration_minutes": 481},
            {"duration_minutes": 1.5},
            {"practised_at": (timezone.now() + timedelta(hours=1)).isoformat()},
            {"practised_at": "2020-10-03T12:05:00"},
            {"confidence": 6},
            {"difficulty": -1},
        )
        for values in invalid:
            with self.subTest(values=values):
                self.assertEqual(
                    self.write("post", self.practice, self.data(**values)).status_code, 400
                )
        self.assertFalse(PracticeLog.objects.exists())
        with self.assertRaises(IntegrityError), transaction.atomic():
            PracticeLog.objects.create(
                user_skill=self.tracked,
                duration_minutes=0,
                activity_type="exercise",
                practised_at=timezone.now(),
            )

    def test_practice_ownership_and_csrf(self):
        foreign_entry = PracticeLog.objects.create(
            user_skill=self.foreign,
            practised_at=timezone.now(),
            duration_minutes=7,
            activity_type="review",
        )
        path = self.practice + f"{foreign_entry.pk}/"
        self.assertEqual(self.client.get(self.practice).json()["count"], 0)
        self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.write("patch", path, {"duration_minutes": 10}).status_code, 404)
        self.assertEqual(self.write("delete", path).status_code, 404)
        self.assertEqual(
            self.client.get(self.practice + f"stats/?skill={self.foreign.pk}").status_code, 404
        )
        self.assertEqual(
            self.write("post", self.practice, self.data(user_skill=self.foreign.pk)).status_code,
            400,
        )
        self.assertEqual(
            self.client.post(self.practice, self.data(), format="json").status_code, 403
        )
        self.assertEqual(APIClient().get(self.practice).status_code, 403)

    def test_archive_prevents_new_logs_and_practice_cannot_be_reassigned(self):
        record = self.write("post", self.practice, self.data()).json()
        self.write("post", f"/api/v1/me/skills/{self.tracked.pk}/archive/")
        self.assertEqual(self.write("post", self.practice, self.data()).status_code, 409)
        path = self.practice + f"{record['id']}/"
        self.assertEqual(
            self.write("patch", path, {"user_skill": self.unpractised.pk}).status_code, 400
        )
        self.assertEqual(self.write("patch", path, {"duration_minutes": 60}).status_code, 200)
        self.assertEqual(self.client.get(path).json()["user_skill"], self.tracked.pk)

    @patch("django.utils.timezone.now", return_value=datetime(2026, 12, 9, 10, tzinfo=UTC))
    def test_dashboard_uses_real_owned_logs_and_utc_periods(self, _now):
        def store(tracked, day, minutes, month=12):
            return PracticeLog.objects.create(
                user_skill=tracked,
                practised_at=datetime(2026, month, day, 9, tzinfo=UTC),
                duration_minutes=minutes,
                activity_type="review",
            )

        store(self.tracked, 8, 20)
        previous = store(self.tracked, 6, 30)
        store(self.tracked, 30, 7, month=11)
        store(self.foreign, 7, 99)
        url = "/api/v1/me/dashboard/"
        result = self.client.get(url).json()
        self.assertEqual(result["active_count"], 2)
        self.assertEqual(result["archived_count"], 0)
        self.assertEqual(result["no_practice_count"], 1)
        self.assertEqual(result["recent_skills"][0]["id"], self.tracked.pk)
        self.assertEqual(result["practice"]["total_minutes"], 57)
        self.assertEqual(result["practice"]["weekly_sessions"], 1)
        self.assertEqual(result["practice"]["monthly_minutes"], 50)
        self.assertEqual(result["practice"]["days_since_practice"], 1)
        self.assertEqual(
            result["practice_activity"][-1], {"week_of": "2026-12-07", "minutes": 20, "sessions": 1}
        )
        self.assertIn({"level": 3, "count": 1}, result["proficiency_distribution"])
        self.assertFalse(result["has_assessment_evidence"])
        filtered = self.client.get(
            self.practice + f"?skill={self.tracked.pk}&from_date=2026-12-06&to_date=2026-12-06"
        ).json()
        self.assertEqual([row["id"] for row in filtered["results"]], [previous.pk])
        self.assertEqual(
            self.client.get(self.practice + "?from_date=2026-12-07&to_date=2026-12-06").status_code,
            400,
        )
        self.write("post", f"/api/v1/me/skills/{self.tracked.pk}/archive/")
        archived = self.client.get(url).json()
        self.assertEqual(archived["archived_count"], 1)
        self.assertEqual(archived["practice"]["total_minutes"], 57)
