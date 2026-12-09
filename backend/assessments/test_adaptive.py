from io import StringIO
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from learning.engine import preferences, recommend
from research.consent import record_consent
from research.dataset import Readiness, build_dataset, completions
from retention.selectors import observations
from skills.models import CompetencyEvidence, Skill, UserSkill

from .adaptive_bank import seed_and_audit
from .adaptive_models import AdaptiveAttempt, AdaptiveBankItem, AdaptiveStart
from .adaptive_policy import SELECTORS, grade, select_v1, target_level
from .adaptive_sessions import published_pool
from .models import (
    AssessmentResult,
    AssessmentSchedule,
    AssessmentVersion,
    QuestionOption,
    QuestionVersion,
)
from .workflows import start as standard_start
from .workflows import submit as standard_submit

BASE = "/api/v1/me/adaptive-attempts/"


class AdaptiveTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_skill_catalogue", stdout=StringIO())
        call_command("seed_assessments", stdout=StringIO())
        call_command("seed_expanded_assessments", stdout=StringIO())
        call_command("seed_learning", stdout=StringIO())
        report = seed_and_audit()
        assert report["created"] == 120
        cls.owner = get_user_model().objects.create_user(email="adaptive-owner@example.invalid")
        cls.other = get_user_model().objects.create_user(email="adaptive-other@example.invalid")
        cls.skill = Skill.objects.get(name="Python")
        cls.track = UserSkill.objects.create(user=cls.owner, skill=cls.skill, proficiency=5)
        cls.other_track = UserSkill.objects.create(user=cls.other, skill=cls.skill)
        cls.empty_track = UserSkill.objects.create(
            user=cls.owner,
            skill=Skill.objects.get(name="Docker"),
        )

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.owner)

    def start(self, **fields):
        return self.client.post(
            BASE,
            {
                "user_skill": self.track.pk,
                "request_id": str(uuid4()),
                **fields,
            },
            format="json",
        )

    def answer(self, data, value=None, *, choose_correct=True):
        attempt = AdaptiveAttempt.objects.get(pk=data["id"])
        current = attempt.items.get(token=data["question"]["assignment"])
        q = next(q for q in attempt.pool if q["identity"] == current.identity)
        if value is None:
            rule = q["rule"]
            expected = rule["expected"]
            if choose_correct:
                value = expected[0] if rule["mode"] == "exact" else expected
            elif rule["mode"] == "exact":
                value = "an incorrect response"
            elif rule["mode"] == "multiple":
                value = [option["id"] for option in q["options"] if option["id"] not in expected]
            else:
                value = next(option["id"] for option in q["options"] if option["id"] != expected)
        response = self.client.post(
            BASE + f"{attempt.pk}/answer/",
            {"assignment": str(current.token), "answer": value},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        return response.data

    def test_seed_is_idempotent_and_availability_requires_coverage(self):
        audit = seed_and_audit(check=True)
        self.assertEqual(seed_and_audit()["created"], 0)
        self.assertTrue(all(data["available"] for data in audit["subjects"].values()))
        data = self.client.get("/api/v1/me/adaptive-availability/").data["skills"]
        self.assertEqual(
            {item["user_skill"]: item["available"] for item in data},
            {
                self.track.pk: True,
                self.empty_track.pk: False,
            },
        )
        self.assertEqual(self.start(user_skill=self.empty_track.pk).status_code, 409)
        AdaptiveBankItem.objects.filter(
            skill=self.skill, question_version__difficulty="advanced"
        ).update(published=False)
        self.assertEqual(self.start().status_code, 409)

    def test_all_release_subjects_reach_the_covering_stopping_target(self):
        skill_ids = (
            AdaptiveBankItem.objects.order_by("skill_id")
            .values_list(
                "skill_id",
                flat=True,
            )
            .distinct()
        )
        for skill in Skill.objects.filter(pk__in=skill_ids):
            with self.subTest(skill=skill.name):
                track, _ = UserSkill.objects.get_or_create(user=self.owner, skill=skill)
                response = self.start(user_skill=track.pk, difficulty="beginner")
                self.assertEqual(response.status_code, 201, response.data)
                data = response.data
                while data["question"] is not None:
                    data = self.answer(data)
                self.assertEqual(data["result"]["answered"], 8)
                self.assertEqual(data["result"]["observed_percentage"], "100.00")
                self.assertEqual(len(data["result"]["topic_coverage"]), 4)
                self.assertFalse(data["result"]["missing_required_topics"])

    def test_bank_administration_is_permission_scoped_and_read_only(self):
        path = "/admin/assessments/adaptivebankitem/"
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(path).status_code, 302)
        staff = get_user_model().objects.create_superuser(
            email="adaptive-inspector@example.invalid"
        )
        self.client.force_login(staff)
        report = self.client.get(path)
        self.assertContains(report, "Current adaptive policy")
        self.assertContains(report, "Web Application Security")
        self.assertNotContains(report, "expected")
        self.assertEqual(self.client.get(path + "add/").status_code, 403)

    def test_start_resume_and_retry_even_after_finishing(self):
        key = str(uuid4())
        started = self.start(request_id=key, difficulty="advanced")
        self.assertEqual(started.status_code, 201)
        data = started.data
        attempt = AdaptiveAttempt.objects.get(pk=data["id"])
        self.assertEqual(attempt.context["starting_difficulty"], "advanced")
        self.assertEqual(data["question"]["difficulty"], "advanced")
        same = self.start()
        self.assertEqual(same.status_code, 200)
        self.assertEqual(same.data["question"], data["question"])
        self.assertEqual(
            self.client.get(BASE + f"{attempt.pk}/").data["question"], data["question"]
        )
        finished = self.client.post(BASE + f"{attempt.pk}/finish/", {}, format="json")
        replay = self.start(request_id=key)
        self.assertEqual(finished.data["result"], replay.data["result"])
        self.assertEqual(replay.data["result"]["status"], "incomplete")
        self.assertEqual(replay.data["result"]["answered"], 0)
        self.assertEqual(AdaptiveAttempt.objects.count(), 1)
        self.assertEqual(AdaptiveStart.objects.count(), 2)

    def test_default_ignores_self_report_and_adjustment_uses_streaks(self):
        result = self.start()
        attempt = AdaptiveAttempt.objects.get(pk=result.data["id"])
        self.assertEqual(
            attempt.context,
            {
                "starting_difficulty": "intermediate",
                "source": "default",
                "prior_assignments": {},
            },
        )
        self.assertEqual(target_level("intermediate", [(1, 1), (1, 1)]), "advanced")
        self.assertEqual(target_level("intermediate", [(0, 1), (0, 2)]), "beginner")
        self.assertEqual(target_level("intermediate", [(1, 1), (1, 2), (1, 1)]), "intermediate")
        self.assertEqual(target_level("intermediate", [(1, 1), (0, 1)]), "intermediate")
        question = {"rule": {"mode": "multiple", "expected": [1, 2]}, "marks": 2}
        self.assertEqual(grade(attempt.policy, question, [1]), 1)
        self.assertEqual(grade(attempt.policy, question, [1, 3]), 0)
        self.assertEqual(grade(attempt.policy, question, [2, 1]), 2)

    def test_coverage_and_exposure_are_prioritized_before_stable_ties(self):
        pool = [
            {"identity": "a", "topic": "Other", "difficulty": "advanced"},
            {"identity": "b", "topic": "Required", "difficulty": "intermediate"},
            {"identity": "c", "topic": "Required", "difficulty": "intermediate"},
        ]
        q, audit = select_v1(pool, ["Required"], {"a"}, {}, {"b": 2}, "advanced")
        self.assertEqual(q["identity"], "c")
        self.assertTrue(audit["difficulty_fallback"])
        q, _ = select_v1(pool, ["Required"], set(), {}, {}, "advanced")
        self.assertEqual(q["identity"], "b")
        self.assertIsNone(select_v1(pool, ["Required"], {"b", "c"}, {}, {}, "advanced"))
        initial = self.start().data
        self.client.post(BASE + f"{initial['id']}/finish/", {}, format="json")
        later = self.start().data
        self.assertNotEqual(initial["question"]["content"], later["question"]["content"])

    def test_answers_are_final_key_is_hidden_and_attempt_completes_once(self):
        data = self.start().data
        attempt_id = data["id"]
        initial = data
        self.assertEqual(
            set(initial["question"]),
            {
                "assignment",
                "number",
                "kind",
                "content",
                "difficulty",
                "marks",
                "options",
            },
        )
        self.assertNotIn("awarded_marks", str(initial))
        self.assertIsNone(initial["result"])
        self.assertEqual(self.client.get(BASE + f"{attempt_id}/result/").status_code, 409)
        invalid = self.client.post(
            BASE + f"{attempt_id}/answer/",
            {
                "assignment": str(uuid4()),
                "answer": "forged value",
            },
            format="json",
        )
        self.assertEqual(invalid.status_code, 400)
        data = self.answer(initial)
        replay = self.answer(initial, value="replacement ignored")
        self.assertEqual(replay["question"], data["question"])
        self.assertEqual(replay["answered"], 1)
        while data["question"] is not None:
            data = self.answer(data)
        result = data["result"]
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["answered"], 8)
        self.assertEqual(result["assigned"], 8)
        self.assertEqual(result["observed_percentage"], "100.00")
        self.assertEqual(result["outcomes"], {"correct": 8, "incorrect": 0, "partial": 0})
        self.assertFalse(result["missing_required_topics"])
        attempt = AdaptiveAttempt.objects.get(pk=attempt_id)
        self.assertEqual(attempt.items.values("identity").distinct().count(), 8)
        self.assertEqual(attempt.items.get(position=2).audit["target_difficulty"], "intermediate")
        self.assertEqual(attempt.items.get(position=3).audit["target_difficulty"], "advanced")
        self.assertEqual(self.client.post(BASE + f"{attempt_id}/finish/").data["result"], result)

    def test_frozen_pool_survives_replacement_and_unpublication(self):
        data = self.start().data
        attempt = AdaptiveAttempt.objects.get(pk=data["id"])
        first = attempt.items.get(position=1)
        old = QuestionVersion.objects.get(question__slug=first.identity, version=1)
        newer = QuestionVersion.objects.create(
            question=old.question,
            version=2,
            kind=old.kind,
            content="A newer edition of the question.",
            difficulty=old.difficulty,
            marks=old.marks,
            explanation=old.explanation,
            practice_topic=old.practice_topic,
            topic=old.topic,
            learning_objective=old.learning_objective,
            rubric=old.rubric,
        )
        QuestionOption.objects.bulk_create(
            [
                QuestionOption(question_version=newer, **entry)
                for entry in old.options.values("content", "position", "is_correct")
            ]
        )
        QuestionVersion.objects.filter(pk=newer.pk).update(is_locked=True)
        AdaptiveBankItem.objects.create(
            skill=self.skill,
            subject="Python",
            question_version=newer,
            published=True,
            review_status=AdaptiveBankItem.Review.AUTHOR_CHECKED,
        )
        AdaptiveBankItem.objects.filter(question_version=old).update(published=False)
        self.assertEqual(
            next(q for q in published_pool(self.skill.pk) if q["identity"] == first.identity)[
                "version"
            ],
            2,
        )
        self.assertEqual(
            self.client.get(BASE + f"{attempt.pk}/").data["question"], data["question"]
        )
        self.assertEqual(self.answer(data)["answered"], 1)

    def test_deadline_wins_and_keeps_partial_result(self):
        data = self.answer(self.start().data)
        attempt = AdaptiveAttempt.objects.get(pk=data["id"])
        with patch("assessments.adaptive_sessions.timezone.now", return_value=attempt.expires_at):
            expired = self.answer(data)
        self.assertEqual(expired["status"], "expired")
        self.assertEqual(expired["result"]["answered"], 1)
        self.assertEqual(expired["result"]["assigned"], 2)
        self.assertEqual(expired["result"]["stop_reason"], "deadline")
        self.assertEqual(attempt.items.filter(answered_at__isnull=False).count(), 1)
        self.assertEqual(
            self.client.get(BASE + f"{attempt.pk}/result/").data["result"], expired["result"]
        )

    def test_exhaustion_reports_missing_coverage(self):
        data = self.start().data
        with patch.dict(SELECTORS, {"adaptive-v1": lambda *args: None}):
            stopped = self.answer(data)
        self.assertEqual(stopped["status"], "insufficient_coverage")
        self.assertEqual(stopped["result"]["stop_reason"], "pool_exhausted")
        self.assertTrue(stopped["result"]["missing_required_topics"])

    def test_account_isolation_and_csrf(self):
        csrf_client = APIClient(enforce_csrf_checks=True)
        self.assertEqual(csrf_client.get(BASE).status_code, 403)
        csrf_client.force_login(self.owner)
        data = {"user_skill": self.track.pk, "request_id": str(uuid4())}
        self.assertEqual(csrf_client.post(BASE, data, format="json").status_code, 403)
        token = csrf_client.get("/api/v1/auth/csrf/").data["csrf_token"]
        started = csrf_client.post(BASE, data, format="json", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(started.status_code, 201)
        detail = BASE + f"{started.data['id']}/"
        self.assertEqual(csrf_client.post(detail + "finish/", {}, format="json").status_code, 403)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(BASE).data["count"], 0)
        self.assertEqual(self.client.get(BASE, {"user_skill": self.track.pk}).status_code, 404)
        self.assertEqual(self.start().status_code, 404)
        for suffix in ("", "result/"):
            self.assertEqual(self.client.get(detail + suffix).status_code, 404)
        for suffix in ("finish/", "answer/"):
            response = self.client.post(
                detail + suffix,
                {
                    "assignment": started.data["question"]["assignment"],
                    "answer": 1,
                },
                format="json",
            )
            self.assertEqual(response.status_code, 404)

    @override_settings(AUTH_RATE_LIMITS={"adaptive_start": (1, 3600)})
    def test_adaptive_write_rate_limits(self):
        self.assertEqual(self.start().status_code, 201)
        self.assertEqual(self.start().status_code, 429)

    def test_adaptive_observations_do_not_replace_retention_or_research_evidence(self):
        record_consent(self.owner, True)
        form = AssessmentVersion.objects.get(
            assessment__slug="python-data-review", status="published"
        )
        attempt, _ = standard_start(self.owner, form, self.track.pk)
        answers = []
        for q in form.snapshot["questions"]:
            rule = q["rule"]
            expected = rule["expected"]
            answers.append(
                {
                    "question_id": q["id"],
                    "answer": expected[0] if rule["mode"] == "exact" else expected,
                }
            )
        standard_submit(self.owner, attempt.pk, answers)
        baseline = list(observations([self.track.pk], timezone.now()).values_list("pk", flat=True))
        schedule = AssessmentSchedule.objects.get(user_skill=self.track).recommended_for
        self.assertTrue(baseline)
        before = list(
            completions([self.owner.pk], timezone.now(), None).values_list("pk", flat=True)
        )
        self.assertEqual(before, [attempt.pk])
        before_report = Readiness()
        before_dataset = list(build_dataset(timezone.now(), before_report))
        data = self.start().data
        adaptive = AdaptiveAttempt.objects.get(pk=data["id"])
        self.assertEqual(adaptive.context["source"], "standard_assessment")
        while data["question"] is not None:
            data = self.answer(data, choose_correct=False)
        self.assertEqual(data["result"]["status"], "completed")
        self.assertEqual(AssessmentResult.objects.count(), 1)
        self.assertEqual(CompetencyEvidence.objects.filter(source="assessment").count(), 1)
        self.assertEqual(
            list(observations([self.track.pk], timezone.now()).values_list("pk", flat=True)),
            baseline,
        )
        self.assertEqual(
            AssessmentSchedule.objects.get(user_skill=self.track).recommended_for, schedule
        )
        self.assertEqual(
            list(completions([self.owner.pk], timezone.now(), None).values_list("pk", flat=True)),
            before,
        )
        after_report = Readiness()
        self.assertEqual(list(build_dataset(timezone.now(), after_report)), before_dataset)
        self.assertEqual(after_report.report(), before_report.report())
        new = [
            row
            for row in recommend(self.owner, preferences(self.owner))
            if row.get("adaptive_observation")
        ]
        self.assertTrue(new)
        self.assertTrue(all(row["adaptive_observation"]["attempt"] == adaptive.pk for row in new))
        self.assertTrue(
            all(row["evidence"] is None and row["policy"] == "learning-v1" for row in new)
        )
        self.assertTrue({"review", "practice", "resource"} <= {row["type"] for row in new})
