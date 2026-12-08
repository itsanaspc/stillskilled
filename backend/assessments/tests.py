from datetime import timedelta
from io import StringIO
from json import dumps
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from skills.models import CompetencyEvidence, Skill, UserSkill

from .models import (
    Assessment,
    AssessmentAttempt,
    AssessmentItem,
    AssessmentResult,
    AssessmentSchedule,
    AssessmentVersion,
    QuestionVersion,
)
from .publishing import publish
from .workflows import submit

ROOT = "/api/v1/"


class AssessmentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_skill_catalogue", stdout=StringIO())
        call_command("seed_assessments", stdout=StringIO())
        users = get_user_model().objects
        cls.owner = users.create_user("assess-owner@example.com")
        cls.other = users.create_user("assess-other@example.com")
        cls.assessment = Assessment.objects.get(slug="python-data-review")
        cls.version = cls.assessment.versions.get(status="published")
        cls.track = UserSkill.objects.create(user=cls.owner, skill=cls.assessment.skill)
        cls.foreign_track = UserSkill.objects.create(user=cls.other, skill=cls.assessment.skill)
        cls.course = f"assessments/{cls.assessment.pk}/"

    def setUp(self):
        self.client = APIClient(enforce_csrf_checks=True)
        self.client.force_login(self.owner)

    def write(self, method, route, body=None):
        token = self.client.get(ROOT + "auth/csrf/").json()["csrf_token"]
        return getattr(self.client, method)(
            ROOT + route, body or {}, format="json", HTTP_X_CSRFTOKEN=token
        )

    def begin(self):
        response = self.write("post", self.course + "start/", {"user_skill": self.track.pk})
        self.assertEqual(response.status_code, 201, response.content)
        return f"me/assessment-attempts/{response.json()['id']}/", response.json()

    def answers(self, version=None):
        items = []
        for question in (version or self.version).snapshot["questions"]:
            value = question["rule"]["expected"]
            items.append(
                {
                    "question_id": question["id"],
                    "answer": value[0] if question["kind"] == "short" else value,
                }
            )
        return {"responses": items}

    def test_catalogue_is_authenticated_filtered_and_hides_unpublished(self):
        draft = Assessment.objects.create(slug="draft-only", skill=self.assessment.skill)
        AssessmentVersion.objects.create(
            assessment=draft,
            version=1,
            title="Draft private content",
            description="Not published",
            duration_minutes=10,
            difficulty="beginner",
        )
        self.assertEqual(APIClient().get(ROOT + "assessments/").status_code, 403)
        catalogue = self.client.get(
            ROOT + f"assessments/?difficulty=beginner&skill={self.assessment.skill_id}"
        ).json()
        self.assertEqual(catalogue["count"], 1)
        self.assertEqual(catalogue["results"][0]["user_skill"], self.track.pk)
        self.assertEqual(self.client.get(ROOT + f"assessments/{draft.pk}/").status_code, 404)
        self.assertEqual(
            self.write(
                "post", f"assessments/{draft.pk}/start/", {"user_skill": self.track.pk}
            ).status_code,
            404,
        )

    def test_seed_is_idempotent_and_creates_no_attempts(self):
        output = StringIO()
        call_command("seed_assessments", stdout=output)
        self.assertIn("Created 0 assessment versions", output.getvalue())
        self.assertEqual(Assessment.objects.count(), 11)
        self.assertEqual(QuestionVersion.objects.count(), 25)
        self.assertFalse(AssessmentAttempt.objects.exists())

    def test_start_resume_timer_and_answer_key_boundary(self):
        route, attempt = self.begin()
        for key in ("rule", "expected", "explanation", "is_correct", "practice_topic", "rubric"):
            self.assertNotIn(key, str(attempt))
        self.assertEqual(attempt["status"], "in_progress")
        self.assertEqual(len(attempt["questions"]), 3)
        row = AssessmentAttempt.objects.get(pk=attempt["id"])
        self.assertEqual(row.expires_at - row.started_at, timedelta(minutes=8))
        repeat = self.write("post", self.course + "start/", {"user_skill": self.track.pk})
        self.assertEqual(repeat.status_code, 200)
        self.assertEqual(repeat.json()["id"], row.pk)
        self.assertEqual(self.client.get(ROOT + route + "result/").status_code, 409)

    def test_csrf_mismatch_archive_and_cross_account_are_rejected(self):
        self.assertEqual(
            self.client.post(
                ROOT + self.course + "start/", {"user_skill": self.track.pk}, format="json"
            ).status_code,
            403,
        )
        self.assertEqual(
            self.write(
                "post", self.course + "start/", {"user_skill": self.foreign_track.pk}
            ).status_code,
            404,
        )
        track = UserSkill.objects.create(
            user=self.owner, skill=Skill.objects.get(normalized_name="sql")
        )
        self.assertEqual(
            self.write("post", self.course + "start/", {"user_skill": track.pk}).status_code, 400
        )
        route, _ = self.begin()
        self.client.force_login(self.other)
        for endpoint in (
            route,
            route + "result/",
            f"me/skills/{self.track.pk}/assessment-history/",
        ):
            self.assertEqual(self.client.get(ROOT + endpoint).status_code, 404)
        self.assertEqual(self.write("patch", route + "responses/", self.answers()).status_code, 404)
        self.assertEqual(self.write("post", route + "submit/", self.answers()).status_code, 404)

    def test_validates_answer_types_membership_duplicate_rows_and_grading_injection(self):
        route, attempt = self.begin()
        respondent = route + "responses/"
        rows = self.answers()["responses"]
        short_answer = next(row for row in rows if isinstance(row["answer"], str))
        for body in (
            {"responses": [{**rows[0], "answer": True}]},
            {"responses": [{**rows[0], "answer": 999999}]},
            {"responses": [{**rows[0], "question_id": 999999}]},
            {"responses": [{**rows[0], "awarded_marks": 100}]},
            {"responses": [rows[0], rows[0]]},
            {"responses": [{**short_answer, "answer": "answer\x00"}]},
            {"percentage": 100, "responses": rows},
        ):
            with self.subTest(body=body):
                self.assertEqual(self.write("patch", respondent, body).status_code, 400)
        token = self.client.get(ROOT + "auth/csrf/").json()["csrf_token"]
        invalid_unicode = dumps({"responses": [{**short_answer, "answer": "\ud800"}]})
        response = self.client.patch(
            ROOT + respondent,
            invalid_unicode,
            content_type="application/json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.client.get(ROOT + route).json()["responses"], [])
        self.assertEqual(self.write("patch", respondent, {"responses": [rows[0]]}).status_code, 200)
        self.assertEqual(len(self.client.get(ROOT + route).json()["responses"]), 1)
        self.assertIsNone(
            AssessmentAttempt.objects.get(pk=attempt["id"]).responses.first().awarded_marks
        )

    def test_single_and_exact_grading_with_persistent_result_and_provenance(self):
        route, attempt = self.begin()
        answers = self.answers()
        answers["responses"][1]["answer"] = "  None  "
        saved = self.write("post", route + "submit/", answers)
        self.assertEqual(saved.status_code, 200, saved.content)
        self.assertEqual(saved.json()["percentage"], 100)
        self.assertTrue(saved.json()["passed"])
        result = self.client.get(ROOT + route + "result/").json()
        self.assertEqual(result["grading_version"], 1)
        self.assertEqual(len(result["feedback"]), 3)
        self.assertIn("explanation", result["feedback"][0])
        evidence = CompetencyEvidence.objects.get(user_skill=self.track)
        self.assertEqual(evidence.assessment_result.attempt_id, attempt["id"])
        self.assertEqual(evidence.value, 100)
        self.assertEqual(evidence.measured_at, evidence.assessment_result.completed_at)
        self.assertEqual(
            self.client.get(ROOT + f"me/skills/{self.track.pk}/evidence/").json()["results"][0][
                "assessment"
            ]["attempt_id"],
            attempt["id"],
        )
        self.assertEqual(
            self.client.get(ROOT + "me/dashboard/").json()["assessments"]["completed_count"], 1
        )
        self.assertEqual(
            self.client.get(ROOT + "me/assessment-stats/").json()["by_skill"][0]["average"], 100
        )

    def test_multiple_choice_exact_set_has_no_partial_credit(self):
        advanced = Assessment.objects.get(slug="python-reliable-processing")
        version = advanced.versions.get(status="published")
        attempt = self.write(
            "post", f"assessments/{advanced.pk}/start/", {"user_skill": self.track.pk}
        ).json()
        answers = self.answers(version)
        answers["responses"][0]["answer"] = answers["responses"][0]["answer"][:1]
        result = self.write(
            "post", f"me/assessment-attempts/{attempt['id']}/submit/", answers
        ).json()
        self.assertEqual((result["total_marks"], result["maximum_marks"]), (1, 3))
        self.assertEqual(result["percentage"], 33.33)
        self.assertFalse(result["passed"])

    def test_duplicate_submission_returns_same_result(self):
        route, _ = self.begin()
        first = self.write("post", route + "submit/", self.answers()).json()
        repeated = self.write("post", route + "submit/", {}).json()
        self.assertEqual(first["id"], repeated["id"])
        self.assertEqual(AssessmentResult.objects.count(), 1)
        self.assertEqual(CompetencyEvidence.objects.count(), 1)
        self.assertEqual(self.write("patch", route + "responses/", self.answers()).status_code, 409)

    def test_expired_attempt_rejects_save_and_submit_and_can_be_replaced(self):
        route, attempt = self.begin()
        now = timezone.now()
        AssessmentAttempt.objects.filter(pk=attempt["id"]).update(
            started_at=now - timedelta(minutes=9), expires_at=now - timedelta(minutes=1)
        )
        expired = self.client.get(ROOT + route).json()
        self.assertEqual(expired["status"], "expired")
        self.assertNotIn("questions", expired)
        for verb, action in (("patch", "responses/"), ("post", "submit/")):
            result = self.write(verb, route + action, self.answers())
            self.assertEqual(result.status_code, 409)
            self.assertEqual(result.json()["code"], "attempt_expired")
        _, restarted = self.begin()
        self.assertNotEqual(restarted["id"], attempt["id"])
        self.assertFalse(AssessmentResult.objects.exists())

    def test_schedule_and_disabled_preference_persist(self):
        preference = f"me/assessment-schedule/{self.track.pk}/"
        configured = self.write("patch", preference, {"interval_days": 60, "enabled": True})
        self.assertEqual(
            configured.json()["recommended_for"],
            (timezone.localdate() + timedelta(days=60)).isoformat(),
        )
        self.assertEqual(
            self.write("patch", preference, {"interval_days": 7, "enabled": True}).status_code, 400
        )
        self.assertEqual(
            self.write(
                "patch",
                f"me/assessment-schedule/{self.foreign_track.pk}/",
                {"interval_days": 30, "enabled": True},
            ).status_code,
            404,
        )
        self.assertEqual(
            self.write("patch", preference, {"interval_days": 60, "enabled": False}).json()[
                "status"
            ],
            "disabled",
        )
        route, _ = self.begin()
        self.assertEqual(self.write("post", route + "submit/", {}).status_code, 200)
        schedule = AssessmentSchedule.objects.get(user_skill=self.track)
        self.assertIsNone(schedule.recommended_for)
        self.assertEqual(schedule.interval_days, 60)

    def test_publishing_new_question_version_keeps_original_attempt_reproducible(self):
        route, original = self.begin()
        item = self.version.items.get(position=2)
        with self.assertRaises(ValidationError):
            item.question_version.save()
        with self.assertRaises(ValidationError):
            self.version.title = "Mutated"
            self.version.save()
        self.version.refresh_from_db()
        updated = AssessmentVersion.objects.create(
            assessment=self.assessment,
            version=2,
            title="Updated Python check",
            description="Revised",
            difficulty="beginner",
            duration_minutes=10,
        )
        question = QuestionVersion.objects.create(
            question=item.question_version.question,
            version=2,
            kind="short",
            content="What integer is 1+1?",
            difficulty="beginner",
            explanation="Adding one and one gives two.",
            practice_topic="Arithmetic",
            rubric={"accepted": ["2"]},
        )
        AssessmentItem.objects.create(
            assessment_version=updated, question_version=question, position=1
        )
        publish(updated.pk)
        self.assertEqual(self.client.get(ROOT + self.course).json()["version"], 2)
        self.assertEqual(
            self.client.get(ROOT + route).json()["assessment"]["version"],
            original["assessment"]["version"],
        )
        self.assertEqual(
            self.write("post", route + "submit/", self.answers()).json()["percentage"], 100
        )

    def test_evidence_source_cannot_be_supplied_or_unlinked(self):
        body = {"source": "assessment", "value": 1, "measured_at": timezone.now().isoformat()}
        self.assertEqual(
            self.write("post", f"me/skills/{self.track.pk}/evidence/", body).status_code, 400
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            CompetencyEvidence.objects.create(
                user_skill=self.track, source="assessment", value=90, measured_at=timezone.now()
            )

    def test_grading_rolls_back_everything_if_evidence_fails(self):
        _, attempt = self.begin()
        with (
            patch(
                "assessments.workflows.CompetencyEvidence.objects.create",
                side_effect=RuntimeError("test rollback"),
            ),
            self.assertRaises(RuntimeError),
        ):
            submit(self.owner, attempt["id"], self.answers()["responses"])
        remaining = AssessmentAttempt.objects.get(pk=attempt["id"])
        self.assertEqual(remaining.status, "in_progress")
        self.assertFalse(remaining.responses.exists())
        self.assertFalse(AssessmentResult.objects.exists())
        self.assertFalse(AssessmentSchedule.objects.exists())

    @override_settings(AUTH_RATE_LIMITS={"assessment_start": (1, 3600)})
    def test_start_rate_limit(self):
        self.begin()
        response = self.write("post", self.course + "start/", {"user_skill": self.track.pk})
        self.assertEqual(response.status_code, 429)
        self.assertGreater(int(response["Retry-After"]), 0)
