from datetime import UTC, datetime, timedelta
from decimal import Decimal
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import Client, SimpleTestCase, TestCase
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from assessments.models import AssessmentItem, AssessmentSchedule, AssessmentVersion
from assessments.publishing import publish
from assessments.workflows import start, submit
from practice.models import PracticeLog
from skills.models import CompetencyEvidence, Skill, UserSkill

from .calculation import classify, crossing_day, elapsed_days, estimate, forecast
from .engine import refresh
from .models import RetentionConfiguration, SkillRetentionSnapshot
from .selectors import active_tracks

NOW = datetime(2026, 6, 1, 12, tzinfo=UTC)
ROOT = "/api/v1/me/"


class CalculationTests(SimpleTestCase):
    def test_zero_half_life_and_long_elapsed_time(self):
        self.assertEqual(estimate(0, 60), Decimal("100.00"))
        self.assertEqual(estimate(60, 60), Decimal("50.00"))
        self.assertEqual(estimate(120, 60), Decimal("25.00"))
        self.assertEqual(estimate(999999, 1), Decimal("0.00"))
        self.assertEqual(elapsed_days(NOW, NOW + timedelta(hours=6)), Decimal("0.25"))

    def test_invalid_inputs_and_risk_boundaries(self):
        for days, half_life in ((-1, 60), (0, 0), (0, 3651), ("nan", 60), (6, "inf")):
            with self.subTest(days=days, half_life=half_life), self.assertRaises(ValueError):
                estimate(days, half_life)
        with self.assertRaises(ValueError):
            elapsed_days(NOW, NOW - timedelta(seconds=1))
        with self.assertRaises(ValueError):
            elapsed_days(NOW.replace(tzinfo=None), NOW)
        for value, risk in (
            (None, "unknown"),
            (100, "low"),
            (80, "low"),
            (79.99, "moderate"),
            (60, "moderate"),
            (59.99, "high"),
            (40, "high"),
            (39.99, "critical"),
            (0, "critical"),
        ):
            with self.subTest(value=value):
                self.assertEqual(classify(value, 80, 60, 40), risk)

    def test_forecast_crossings_with_rounding(self):
        parameters = {
            "half_life_days": 60,
            "low_threshold": 80,
            "moderate_threshold": 60,
            "high_threshold": 40,
        }
        projected = forecast(NOW, NOW + timedelta(days=30), parameters)
        self.assertEqual([point["days"] for point in projected["points"]], [7, 30, 90])
        self.assertEqual(
            [point["index"] for point in projected["points"]],
            [float(estimate(days, 60)) for days in (37, 60, 120)],
        )
        for entry in projected["crossings"]:
            threshold = entry["threshold"]
            day = crossing_day(threshold, 60)
            self.assertGreaterEqual(estimate(day - 1, 60), threshold)
            self.assertLess(estimate(day, 60), threshold)
            self.assertEqual(entry["date"], (NOW + timedelta(days=day)).date().isoformat())


class RetentionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_skill_catalogue", stdout=StringIO())
        with patch("assessments.publishing.timezone.now", return_value=NOW - timedelta(days=365)):
            call_command("seed_assessments", stdout=StringIO())
        cls.owner = get_user_model().objects.create_user("retention-owner@example.com")
        cls.other = get_user_model().objects.create_user("retention-other@example.com")
        cls.version = AssessmentVersion.objects.get(
            assessment__slug="python-data-review", status="published"
        )
        cls.track = UserSkill.objects.create(user=cls.owner, skill=cls.version.assessment.skill)
        cls.other_track = UserSkill.objects.create(
            user=cls.other, skill=cls.version.assessment.skill
        )

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.owner)

    def result(self, days, *, track=None, version=None, answer_count=None, wrong_first=False):
        track = track or self.track
        version = version or self.version
        date = NOW - timedelta(days=days)
        with patch("assessments.workflows.timezone.now", return_value=date):
            attempt, _ = start(track.user, version, track.pk)
            responses = []
            for position, question in enumerate(version.snapshot["questions"]):
                rule = question["rule"]
                if answer_count is not None and position >= answer_count:
                    break
                answer = rule["expected"][0] if rule["mode"] == "exact" else rule["expected"]
                if wrong_first and position == 0:
                    answer = None
                responses.append({"question_id": question["id"], "answer": answer})
            return submit(track.user, attempt.pk, responses)

    def get(self, route, *, http=200):
        with patch("retention.views.timezone.now", return_value=NOW):
            reply = self.client.get(ROOT + route)
        self.assertEqual(reply.status_code, http, reply.content)
        return reply.json()

    def detail(self, *, track=None):
        return self.get(f"skills/{(track or self.track).pk}/retention/")

    def history(self):
        return self.get(f"skills/{self.track.pk}/retention/history/")["results"]

    def test_authentication_ownership_and_read_only_api(self):
        self.assertEqual(APIClient().get(ROOT + "retention/").status_code, 403)
        for suffix in ("", "history/", "forecast/"):
            self.get(f"skills/{self.other_track.pk}/retention/" + suffix, http=404)
        collection = self.get(f"retention/?ids={self.track.pk},{self.other_track.pk}")
        self.assertEqual(
            [result["user_skill"] for result in collection["results"]], [self.track.pk]
        )
        self.assertEqual(
            self.client.patch(
                ROOT + f"skills/{self.track.pk}/retention/", {"index": 100}
            ).status_code,
            405,
        )
        self.get("retention/?ids=invalid", http=400)

    def test_insufficient_self_report_unanswered_and_future_results(self):
        self.result(9, answer_count=0)
        self.result(6, answer_count=1)
        self.result(-1)
        CompetencyEvidence.objects.create(
            user_skill=self.track, source="self_reported", measured_at=NOW, value=5
        )
        snapshot = self.detail()
        self.assertEqual(
            (snapshot["index"], snapshot["risk"], snapshot["quality"]),
            (None, "unknown", "insufficient"),
        )
        self.assertEqual(snapshot["recommendation"]["kind"], "initial")
        self.assertEqual(self.get(f"skills/{self.track.pk}/retention/forecast/")["points"], [])
        self.assertFalse(SkillRetentionSnapshot.objects.exists())

    def test_measured_score_practice_and_index_are_distinct(self):
        result = self.result(60, wrong_first=True)
        old = self.detail()
        PracticeLog.objects.create(
            user_skill=self.track,
            practised_at=NOW - timedelta(days=1),
            duration_minutes=45,
            activity_type="review",
        )
        PracticeLog.objects.create(
            user_skill=self.track,
            practised_at=NOW + timedelta(days=1),
            duration_minutes=100,
            activity_type="review",
        )
        current = self.detail()
        self.assertEqual(old["index"], current["index"])
        self.assertEqual(current["index"], 50)
        self.assertEqual(current["baseline"]["score"], float(result.percentage))
        self.assertEqual(current["practice"]["total_minutes"], 45)
        self.assertEqual(current["practice"]["recent_sessions"], 1)
        self.assertEqual(current["practice"]["recent_active_days"], 1)
        result.refresh_from_db()
        self.assertEqual(float(result.percentage), current["baseline"]["score"])

    def test_repeat_comparability_and_fresh_baseline(self):
        self.result(30)
        previous = self.detail()
        self.result(12)
        new = self.detail()
        self.assertGreater(new["index"], previous["index"])
        self.assertEqual(new["quality"], "stronger")
        self.assertEqual(new["observations"]["comparable_attempts"], 2)
        self.assertTrue(new["observations"]["repeated_question_exposure"])
        advanced = AssessmentVersion.objects.get(
            assessment__slug="python-reliable-processing", status="published"
        )
        self.result(1, version=advanced)
        other_scope = self.detail()
        self.assertEqual(other_scope["quality"], "limited")
        self.assertEqual(other_scope["observations"]["comparable_attempts"], 1)
        self.assertEqual(other_scope["baseline"]["difficulty"], "advanced")

    def test_publishing_a_new_question_version_starts_a_separate_comparison_group(self):
        self.result(20)
        old = self.version
        draft = AssessmentVersion.objects.create(
            assessment=old.assessment,
            version=old.version + 1,
            title=old.title,
            description=old.description,
            difficulty=old.difficulty,
            duration_minutes=old.duration_minutes,
            passing_percentage=old.passing_percentage,
        )
        for item in old.items.all():
            AssessmentItem.objects.create(
                assessment_version=draft,
                question_version=item.question_version,
                position=item.position,
            )
        with patch("assessments.publishing.timezone.now", return_value=NOW - timedelta(days=10)):
            new = publish(draft.pk)
        self.result(5, version=new)
        row = self.detail()
        self.assertEqual(row["baseline"]["version"], new.version)
        self.assertEqual(row["observations"]["comparable_attempts"], 1)
        self.assertTrue(row["observations"]["repeated_question_exposure"])

    def test_recommendation_respects_disabled_and_due_schedules(self):
        self.result(120)
        schedule = AssessmentSchedule.objects.get(user_skill=self.track)
        schedule.status = "disabled"
        schedule.recommended_for = None
        schedule.interval_days = 90
        schedule.save()
        row = self.detail()
        self.assertEqual(row["risk"], "critical")
        self.assertEqual(row["recommendation"]["kind"], "review")
        self.assertIn("scheduling is disabled", row["recommendation"]["reason"])
        schedule.status = "scheduled"
        schedule.recommended_for = NOW.date()
        schedule.save()
        self.assertEqual(self.detail()["recommendation"]["kind"], "reassess")
        schedule.refresh_from_db()
        self.assertEqual(schedule.interval_days, 90)
        self.assertEqual(schedule.recommended_for, NOW.date())
        summary = self.get("retention/summary/")
        self.assertEqual(summary["risk_counts"]["critical"], 1)
        self.assertEqual(len(self.get("retention/recommendations/")["results"]), 1)

    def test_snapshot_history_is_reproducible_idempotent_and_survives_evidence_loss(self):
        result = self.result(60)
        selected = active_tracks().filter(pk=self.track.pk)
        self.assertEqual(refresh(selected, dry_run=True, now=NOW), (1, 0))
        self.assertFalse(SkillRetentionSnapshot.objects.exists())
        self.assertEqual(refresh(selected, now=NOW), (1, 0))
        RetentionConfiguration.objects.create(half_life_days=120, change_reason="Version trial")
        self.assertEqual(refresh(selected, now=NOW + timedelta(hours=3)), (0, 1))
        self.assertNotEqual(self.detail()["index"], 50)
        saved = self.history()[0]
        self.assertEqual(saved["index"], 50)
        self.assertEqual(saved["parameters"]["half_life_days"], 60)
        baseline = datetime.fromisoformat(saved["inputs"]["baseline"]["measured_at"])
        calculated = datetime.fromisoformat(saved["calculated_at"])
        self.assertEqual(
            estimate(elapsed_days(baseline, calculated), saved["parameters"]["half_life_days"]),
            Decimal("50.00"),
        )
        result.evidence.delete()
        self.assertIsNone(self.detail()["index"])
        self.assertFalse(self.history()[0]["evidence_available"])
        self.assertEqual(self.history()[0]["index"], 50)

    def test_archived_history_and_command_filters(self):
        self.result(7)
        options = {"stdout": StringIO(), "user": self.owner.pk, "skill": self.track.skill_id}
        with patch("retention.engine.timezone.now", return_value=NOW):
            call_command("refresh_retention", **options)
            self.track.is_archived = True
            self.track.save(update_fields=["is_archived"])
            call_command("refresh_retention", **options)
        self.assertEqual(self.get("retention/")["count"], 0)
        self.assertTrue(self.detail()["archived"])
        self.assertIsNone(self.detail()["recommendation"])
        self.assertEqual(len(self.history()), 1)
        with self.assertRaises(CommandError):
            call_command("refresh_retention", batch_size=0)

    def test_configuration_validation_and_immutability(self):
        for fields in ({"half_life_days": 0}, {"high_threshold": 81}, {"practice_gap_days": 366}):
            with self.subTest(fields=fields), self.assertRaises(ValidationError):
                RetentionConfiguration.objects.create(change_reason="Invalid trial", **fields)
        config = RetentionConfiguration.objects.first()
        config.half_life_days += 10
        with self.assertRaises(ValidationError):
            config.save()

    def test_portfolio_queries_are_batched(self):
        self.result(7)
        with CaptureQueriesContext(connection) as initial:
            self.get("retention/")
        skills = Skill.objects.exclude(pk=self.track.skill_id)[:12]
        UserSkill.objects.bulk_create([UserSkill(user=self.owner, skill=skill) for skill in skills])
        with CaptureQueriesContext(connection) as expanded:
            rows = self.get("retention/")["results"]
        self.assertEqual(len(rows), 13)
        self.assertEqual(len(expanded), len(initial))
        self.assertLessEqual(len(expanded), 10)

    def test_admin_can_publish_configuration_and_only_read_history(self):
        first = RetentionConfiguration.objects.first()
        self.result(9)
        refresh(active_tracks().filter(pk=self.track.pk), now=NOW)
        snapshot = SkillRetentionSnapshot.objects.get(user_skill=self.track)
        admin_page = "/admin/retention/"
        add = admin_page + "retentionconfiguration/add/"
        client = Client()
        client.force_login(self.owner)
        self.assertEqual(client.get(add).status_code, 302)
        operator = get_user_model().objects.create_superuser(
            "retention-admin@example.com", password="Retention-operator-example-48"
        )
        client.force_login(operator)
        self.assertEqual(client.get(add).status_code, 200)
        fields = {
            **first.parameters(),
            "half_life_days": 80,
            "change_reason": "Reviewed pilot assumption",
        }
        self.assertEqual(client.post(add, fields).status_code, 302)
        self.assertEqual(RetentionConfiguration.objects.first().half_life_days, 80)
        first.refresh_from_db()
        self.assertEqual(first.half_life_days, 60)
        snapshot_url = admin_page + f"skillretentionsnapshot/{snapshot.pk}/change/"
        self.assertEqual(client.get(snapshot_url).status_code, 200)
        self.assertEqual(client.post(snapshot_url, {"index": 99}).status_code, 403)
