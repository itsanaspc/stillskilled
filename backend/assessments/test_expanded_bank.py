from dataclasses import replace
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from skills.models import UserSkill

from .expanded_bank import read_bank, validate_source
from .models import AssessmentVersion, QuestionVersion
from .workflows import start, submit


class ExpandedBankTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for command in ("seed_skill_catalogue", "seed_assessments"):
            call_command(command, stdout=StringIO())
        cls.original = dict(AssessmentVersion.objects.values_list("id", "snapshot"))
        call_command("seed_expanded_assessments", stdout=StringIO())
        cls.form_a = AssessmentVersion.objects.get(assessment__slug="phase61-python-beginner")
        cls.form_b = AssessmentVersion.objects.get(assessment__slug="phase61-python-beginner-b")
        cls.owner = get_user_model().objects.create_user("bank-owner@example.com")
        cls.other = get_user_model().objects.create_user("bank-other@example.com")
        cls.tracked = UserSkill.objects.create(user=cls.owner, skill=cls.form_a.assessment.skill)

    def test_full_structural_audit_idempotency_and_historical_snapshots(self):
        output = StringIO()
        call_command("seed_expanded_assessments", stdout=output)
        self.assertIn("Created 0 versions", output.getvalue())
        self.assertEqual(QuestionVersion.objects.count(), 117)
        self.assertEqual(AssessmentVersion.objects.filter(status="published").count(), 57)
        self.assertEqual(
            self.original,
            dict(
                AssessmentVersion.objects.filter(pk__in=self.original).values_list("id", "snapshot")
            ),
        )
        self.assertEqual(
            AssessmentVersion.objects.exclude(subject="").values("subject").distinct().count(), 15
        )
        call_command("validate_question_bank", stdout=StringIO())

    def test_source_reports_duplicates_and_missing_coverage(self):
        bank = read_bank()
        form = bank[0]
        duplicate = replace(form.items[1], prompt=form.items[0].prompt)
        changed = replace(form, items=(form.items[0], duplicate))
        results = validate_source([changed, *bank[1:-1]])
        self.assertTrue(any("duplicate question content" in line for line in results))
        self.assertTrue(any("missing advanced" in line for line in results))

    def test_topic_and_difficulty_include_safe_objectives_and_parallel_forms(self):
        client = APIClient()
        client.force_authenticate(self.owner)
        response = client.get(
            "/api/v1/assessments/",
            {"subject": "Python", "topic": "Sequences", "difficulty": "beginner"},
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["count"], 2)
        for entry in payload["results"]:
            self.assertEqual(entry["form_group"], "python-beginner")
            self.assertIn("Read slice boundaries", entry["learning_objectives"])
        self.assertNotIn("expected", str(payload))
        self.assertNotIn("explanation", str(payload))

    def test_exposure_is_derived_same_form_reuse_and_account_scoped(self):
        first, _ = start(self.owner, self.form_a, self.tracked.pk)
        submit(self.owner, first.pk, [])
        second, _ = start(self.owner, self.form_a, self.tracked.pk)
        submit(self.owner, second.pk, [])
        alternate, _ = start(self.owner, self.form_b, self.tracked.pk)
        client = APIClient()
        client.force_authenticate(self.owner)
        route = "/api/v1/me/assessment-attempts/{}/exposure/"
        first_body = client.get(route.format(first.pk)).json()
        second_body = client.get(route.format(second.pk)).json()
        alternate_body = client.get(route.format(alternate.pk)).json()
        self.assertEqual(first_body["repeated_count"], 0)
        self.assertEqual(second_body["repeated_count"], 2)
        self.assertEqual(alternate_body["repeated_count"], 0)
        self.assertTrue(all(item["question_key"] for item in first_body["questions"]))
        self.assertNotIn("rule", str(second_body))
        client.force_authenticate(self.other)
        self.assertEqual(client.get(route.format(second.pk)).status_code, 404)
