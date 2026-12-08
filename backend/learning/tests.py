from datetime import UTC, datetime, timedelta
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from assessments.models import AssessmentSchedule, AssessmentVersion
from assessments.workflows import start, submit
from practice.models import PracticeLog
from skills.models import CompetencyEvidence, Skill, UserSkill

from .engine import local_day, preferences, rank, recommend
from .models import (
    ActivityTemplate,
    Event,
    Item,
    Plan,
    Preference,
    Prerequisite,
    Resource,
    validate_resource_url,
)
from .planning import generate, progress, update_item

ROOT = "/api/v1/me/learning/"


class LearningTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for name in (
            "seed_skill_catalogue",
            "seed_assessments",
            "seed_expanded_assessments",
            "seed_learning",
        ):
            call_command(name, stdout=StringIO())
        cls.user = get_user_model().objects.create_user("learning-owner@example.invalid")
        cls.other = get_user_model().objects.create_user("learning-other@example.invalid")
        cls.track = UserSkill.objects.create(user=cls.user, skill=Skill.objects.get(name="Python"))
        cls.other_track = UserSkill.objects.create(user=cls.other, skill=cls.track.skill)

    def setUp(self):
        self.client = APIClient(enforce_csrf_checks=True)
        self.client.force_login(self.user)
        self.now = timezone.now()
        self.today = self.now.date()

    def write(self, path, body=None, method="post"):
        token = self.client.get("/api/v1/auth/csrf/").json()["csrf_token"]
        return getattr(self.client, method)(
            ROOT + path, body or {}, format="json", HTTP_X_CSRFTOKEN=token
        )

    def configure(self, **values):
        return self.write("preferences/", {"days": list(range(7)), **values}, "patch")

    def assigned(self, **values):
        result = self.configure(daily_minutes=15, max_activities=1, **values)
        self.assertEqual(result.status_code, 200, result.content)
        response = self.write("plans/generate/")
        self.assertEqual(response.status_code, 200, response.content)
        plan = response.json()["results"][0]
        self.assertTrue(plan["items"])
        return plan, plan["items"][0]

    def test_preferences_are_validated_scoped_and_read_only_by_default(self):
        self.assertEqual(self.client.get(ROOT + "preferences/").json()["daily_minutes"], 30)
        self.assertFalse(Preference.objects.exists())
        for body in (
            {"daily_minutes": 241},
            {"timezone": "Moon/Base"},
            {"days": []},
            {"priority": 100},
        ):
            self.assertEqual(self.write("preferences/", body, "patch").status_code, 400)
        goal = {"objective": "Read control flow", "target_date": None}
        self.assertEqual(
            self.configure(goals=[{**goal, "user_skill": self.other_track.pk}]).status_code, 400
        )
        result = self.configure(
            goals=[{**goal, "user_skill": self.track.pk}], timezone="Asia/Kolkata"
        )
        self.assertEqual(result.json()["goals"][0]["user_skill"], self.track.pk)
        local = local_day(preferences(self.user), datetime(2026, 12, 8, 21, tzinfo=UTC))
        self.assertEqual(local.isoformat(), "2026-12-09")

    def test_idempotent_seed_and_urls(self):
        output = StringIO()
        call_command("seed_learning", stdout=output)
        self.assertIn("Added 0 resources and 0 activities", output.getvalue())
        self.assertEqual(Resource.objects.filter(verification="verified").count(), 45)
        self.assertEqual(ActivityTemplate.objects.count(), 45)
        for url in (
            "javascript:alert(1)",
            "https://example.com@localhost",
            "https://127.0.0.1",
            "https://test.internal",
        ):
            with self.assertRaises(ValidationError):
                validate_resource_url(url)
        self.assertEqual(
            self.client.get("/api/v1/learning/resources/?resource_type=reading").json()["count"], 45
        )

    def test_required_graph_cycles_and_mismatched_topics_fail(self):
        first, second = Skill.objects.get(name="Git"), Skill.objects.get(name="Linux")
        Prerequisite.objects.create(skill=first, requires_skill=second, reason="Foundations")
        with self.assertRaisesMessage(ValidationError, "cycle"):
            Prerequisite.objects.create(skill=second, requires_skill=first, reason="Foundations")
        Prerequisite.objects.create(
            skill=second, requires_skill=first, optional=True, reason="Suggested"
        )
        with self.assertRaises(ValidationError):
            Prerequisite.objects.create(skill=first, requires_skill=first, reason="Self edge")

    def test_empty_disabled_archived_and_research_independence(self):
        suggestions = self.client.get(ROOT + "recommendations/").json()["results"]
        self.assertIn("initial_assessment", {row["type"] for row in suggestions})
        self.assertEqual({row["method"] for row in suggestions}, {"deterministic"})
        self.assertFalse(Plan.objects.exists())
        self.track.is_archived = True
        self.track.save()
        self.assertEqual(self.client.get(ROOT + "recommendations/").json()["results"], [])
        self.other_track.delete()
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(ROOT + "recommendations/").json()["count"], 0)
        self.configure(enabled=False)
        self.assertEqual(self.write("plans/generate/").status_code, 409)
        self.assertFalse(Plan.objects.exists())

    def test_sparse_evidence_and_protected_question_content(self):
        self.assertEqual(
            self.client.get(ROOT + "topic-evidence/").json()["results"][0]["status"], "no_history"
        )
        version = AssessmentVersion.objects.get(
            assessment__slug="python-data-review", status="published"
        )
        attempt, _ = start(self.user, version, self.track.pk)
        question = next(
            row for row in version.snapshot["questions"] if row["rule"]["mode"] == "exact"
        )
        submit(
            self.user,
            attempt.pk,
            [{"question_id": question["id"], "answer": "original-wrong-reply"}],
        )
        data = self.client.get(ROOT + "topic-evidence/").json()["results"][0]
        self.assertEqual(data["status"], "observed")
        self.assertIn("review_suggested", {topic["status"] for topic in data["topics"]})
        for protected in (
            "original-wrong-reply",
            '"rule"',
            "'content'",
            "expected",
            "is_correct",
            question["explanation"],
        ):
            self.assertNotIn(protected, str(data))
        with CaptureQueriesContext(connection) as queries:
            rows = recommend(self.user, preferences(self.user))
        self.assertTrue(rows)
        self.assertLessEqual(len(queries), 15)

    def test_ranking_is_bounded_and_explained(self):
        self.assertEqual(rank({"assessment": (1, "Review")}), 26)
        self.assertEqual(rank({}, -20), 0)
        self.assertEqual(rank({}, 200), 100)
        self.configure(
            goals=[{"user_skill": self.track.pk, "objective": "Control flow", "target_date": None}]
        )
        rows = recommend(self.user, preferences(self.user), self.now)
        self.assertEqual(rows, recommend(self.user, preferences(self.user), self.now))
        self.assertTrue(all(row["reasons"] and row["limitations"] for row in rows))
        self.assertTrue(any("goal" in row["factors"] for row in rows))

    def test_daily_weekly_budget_duplicates_and_rest_days(self):
        self.configure(daily_minutes=15, max_activities=1)
        ids = generate(self.user, self.today, True, False, self.now)
        self.assertEqual(ids, generate(self.user, self.today, True, False, self.now))
        plans = Plan.objects.filter(pk__in=ids)
        keys = []
        for plan in plans:
            items = list(plan.items.all())
            self.assertLessEqual(sum(item.minutes for item in items), 15)
            self.assertLessEqual(len(items), 1)
            keys.extend(item.key for item in items)
        self.assertTrue(keys)
        self.assertEqual(len(set(keys)), len(keys))
        self.write("preferences/", {"days": [(self.today.weekday() + 1) % 7]}, "patch")
        self.assertEqual(self.write("plans/generate/").status_code, 409)

    def test_transitions_feedback_and_progress_deduplicate_practice(self):
        plan, activity = self.assigned()
        route = f"items/{activity['id']}/"
        self.assertEqual(self.write(route + "start/").json()["state"], "in_progress")
        log = PracticeLog.objects.create(
            user_skill=self.track,
            practised_at=self.now,
            duration_minutes=13,
            activity_type="exercise",
        )
        for _ in range(2):
            self.assertEqual(
                self.write(
                    route + "complete/", {"practice_log": log.pk, "actual_minutes": 17}
                ).json()["state"],
                "completed",
            )
        self.assertEqual(Event.objects.filter(item_id=activity["id"], action="complete").count(), 1)
        self.assertFalse(CompetencyEvidence.objects.filter(user_skill=self.track).exists())
        self.assertEqual(
            progress(self.user, self.today, self.today, self.today)["reported_minutes"], 13
        )
        self.assertEqual(self.write(route + "skip/").status_code, 409)
        for _ in range(2):
            self.assertEqual(
                self.write(route + "feedback/", {"value": "not_helpful"}).status_code, 200
            )
        self.assertEqual(Event.objects.filter(item_id=activity["id"], action="feedback").count(), 1)
        self.assertEqual(self.write("feedback/reset/").status_code, 204)
        self.assertTrue(Event.objects.filter(item_id=activity["id"], action="feedback").exists())
        self.write("plans/generate/", {"regenerate": True})
        self.assertEqual(Item.objects.get(pk=activity["id"], plan_id=plan["id"]).state, "completed")

    def test_reschedule_replace_skip_and_saved_provenance(self):
        plan, activity = self.assigned()
        new_day = self.today + timedelta(days=1)
        moved = update_item(self.user, activity["id"], "reschedule", {"date": new_day}, self.now)
        original = Item.objects.get(pk=activity["id"])
        self.assertEqual(original.state, "rescheduled")
        self.assertEqual(moved.recommendation, original.recommendation)
        replaced = update_item(self.user, moved.pk, "replace", {}, self.now)
        self.assertNotEqual(replaced.key, moved.key)
        self.assertEqual(update_item(self.user, replaced.pk, "skip", {}, self.now).state, "skipped")
        self.assertEqual(self.client.get(ROOT + f"plans/{plan['id']}/").status_code, 200)

    def test_reassessment_preferences_and_availability(self):
        schedule = AssessmentSchedule.objects.create(
            user_skill=self.track, reason="preference", recommended_for=self.today
        )
        version = AssessmentVersion.objects.get(
            assessment__slug="python-data-review", status="published"
        )
        attempt, _ = start(self.user, version, self.track.pk)
        submit(self.user, attempt.pk, [])
        schedule.refresh_from_db()
        schedule.recommended_for = self.today + timedelta(days=1)
        schedule.save()
        self.assertIn(
            "reassessment", {row["type"] for row in recommend(self.user, preferences(self.user))}
        )
        schedule.status, schedule.recommended_for = "disabled", None
        schedule.save()
        self.assertNotIn(
            "reassessment", {row["type"] for row in recommend(self.user, preferences(self.user))}
        )

    def test_cross_account_access_auth_and_csrf(self):
        plan, activity = self.assigned()
        self.assertEqual(APIClient().get(ROOT + "plans/").status_code, 403)
        self.assertEqual(
            self.client.post(ROOT + "plans/generate/", {}, format="json").status_code, 403
        )
        self.assertEqual(
            self.write(f"items/{activity['id']}/complete/", {"score": 100}).status_code, 400
        )
        foreign_log = PracticeLog.objects.create(
            user_skill=self.other_track,
            practised_at=self.now,
            duration_minutes=5,
            activity_type="review",
        )
        self.assertEqual(
            self.write(
                f"items/{activity['id']}/complete/", {"practice_log": foreign_log.pk}
            ).status_code,
            404,
        )
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(ROOT + f"plans/{plan['id']}/").status_code, 404)
        self.assertEqual(
            self.client.get(ROOT + f"topic-evidence/?skill={self.track.pk}").status_code, 404
        )
        self.assertEqual(self.write(f"items/{activity['id']}/complete/").status_code, 404)

    def test_preference_less_than_content_duration_saves_empty_plan(self):
        self.configure(daily_minutes=5)
        AssessmentVersion.objects.filter(assessment__skill=self.track.skill).update(
            duration_minutes=20
        )
        response = self.write("plans/generate/")
        self.assertEqual(response.json()["results"][0]["items"], [])
        with patch("learning.engine.MAX_SKILLS", 0):
            self.assertEqual(recommend(self.user, preferences(self.user)), [])

    @override_settings(AUTH_RATE_LIMITS={"learning_generate": (1, 300)})
    def test_plan_generation_is_rate_limited(self):
        self.configure()
        self.assertEqual(self.write("plans/generate/").status_code, 200)
        self.assertEqual(self.write("plans/generate/").status_code, 429)

    def test_deactivated_resource_preserves_history_and_hides_link(self):
        plan, activity = self.assigned(formats=["reading"])
        resource = activity["recommendation"]["resource"]
        Resource.objects.filter(pk=resource).update(active=False)
        saved = self.client.get(ROOT + f"plans/{plan['id']}/").json()["items"][0]
        self.assertFalse(saved["available"])
        self.assertNotIn("url", saved["recommendation"])
        self.assertIn("url", Item.objects.get(pk=activity["id"]).recommendation)
        self.assertEqual(self.write(f"items/{activity['id']}/start/").status_code, 409)

    def test_regeneration_reuses_unchanged_planned_items(self):
        plan, activity = self.assigned()
        response = self.write("plans/generate/", {"regenerate": True})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Item.objects.get(plan_id=plan["id"]).pk, activity["id"])
