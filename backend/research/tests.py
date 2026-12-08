import csv
import json
from datetime import UTC, datetime, timedelta
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client, TestCase
from rest_framework.test import APIClient

from assessments.models import AssessmentVersion
from assessments.workflows import start, submit
from practice.models import PracticeLog
from skills.models import UserSkill

from .consent import POLICY_VERSION, record_consent
from .dataset import Readiness, build_dataset, pseudonym
from .exports import readiness
from .models import ResearchConsentEvent, ResearchPrivacyMarker

BASE = datetime(2025, 6, 1, 12, tzinfo=UTC)
CONSENT = "/api/v1/me/research-consent/"


class ResearchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_skill_catalogue", stdout=StringIO())
        with patch("assessments.publishing.timezone.now", return_value=BASE - timedelta(days=2)):
            call_command("seed_assessments", stdout=StringIO())
        cls.version = AssessmentVersion.objects.get(
            assessment__slug="python-data-review", status="published"
        )
        cls.advanced = AssessmentVersion.objects.get(
            assessment__slug="python-reliable-processing", status="published"
        )
        cls.owner = get_user_model().objects.create_user(
            "participant-one@example.com", first_name="SensitiveName"
        )
        cls.other = get_user_model().objects.create_user("participant-two@example.com")
        cls.tracked = UserSkill.objects.create(user=cls.owner, skill=cls.version.assessment.skill)
        cls.foreign = UserSkill.objects.create(user=cls.other, skill=cls.version.assessment.skill)

    def opt_in(self, member=None, *, when=BASE):
        with patch("research.consent.timezone.now", return_value=when):
            return record_consent(member or self.owner, True)

    def result(self, day, *, track=None, version=None, answered=None):
        track = track or self.tracked
        version = version or self.version
        opened = BASE + timedelta(days=day)
        with patch("assessments.workflows.timezone.now", return_value=opened):
            attempt, _ = start(track.user, version, track.pk)
        answers = []
        for question in version.snapshot["questions"][:answered]:
            expected = question["rule"]["expected"]
            answers.append(
                {
                    "question_id": question["id"],
                    "answer": expected[0] if question["rule"]["mode"] == "exact" else expected,
                }
            )
        with patch(
            "assessments.workflows.timezone.now", return_value=opened + timedelta(minutes=1)
        ):
            return submit(track.user, attempt.pk, answers)

    def evaluate(self, day=30):
        report = Readiness()
        return list(build_dataset(BASE + timedelta(days=day), report)), report.report()

    def test_consent_defaults_csrf_policy_and_cross_account_isolation(self):
        client = APIClient(enforce_csrf_checks=True)
        self.assertEqual(client.get(CONSENT).status_code, 403)
        client.force_login(self.owner)
        self.assertFalse(client.get(CONSENT).json()["participating"])
        body = {"participating": True, "policy_version": POLICY_VERSION}
        self.assertEqual(client.patch(CONSENT, body, format="json").status_code, 403)
        csrf = client.get("/api/v1/auth/csrf/").json()["csrf_token"]
        for invalid in [{"policy_version": "old"}, {"user": str(self.other.pk)}]:
            response = client.patch(
                CONSENT, {**body, **invalid}, format="json", HTTP_X_CSRFTOKEN=csrf
            )
            self.assertEqual(response.status_code, 400)
        for expected in (True, True, False):
            response = client.patch(
                CONSENT, {**body, "participating": expected}, format="json", HTTP_X_CSRFTOKEN=csrf
            )
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["participating"], expected)
        self.assertEqual(ResearchConsentEvent.objects.filter(user=self.owner).count(), 2)
        self.assertIsNotNone(ResearchPrivacyMarker.objects.get().invalidated_at)
        client.force_login(self.other)
        state = client.get(CONSENT).json()
        self.assertFalse(state["participating"])
        self.assertIsNone(state["recorded_at"])

    def test_eligible_pairs_exclude_non_participants_and_pre_consent_results(self):
        self.opt_in()
        self.result(-1)
        self.result(2)
        self.result(10)
        self.result(1, track=self.foreign)
        self.result(6, track=self.foreign)
        dataset, report = self.evaluate()
        features, labels = dataset[0]
        self.assertEqual(report["eligible_pairs"], 1)
        self.assertEqual(report["consenting_participants"], 1)
        self.assertEqual(report["completed_assessments"], 2)
        self.assertEqual(report["represented_participants"], 1)
        self.assertEqual(report["exclusion_reasons"]["before_current_consent"], 1)
        self.assertEqual(report["question_overlap_distribution"], {"complete overlap": 1})
        self.assertEqual(features["participant"], pseudonym("participant", self.owner.pk))
        self.assertNotEqual(features["participant"], str(self.owner.pk))
        self.assertNotIn("followup_score", features)
        self.assertEqual(labels["followup_score"], 100)

    def test_reject_incompatible_forms_gaps_coverage_and_unavailable_evidence(self):
        self.opt_in()
        self.result(1, answered=1)
        self.result(2)
        self.result(3)
        self.result(7, version=self.advanced)
        last = self.result(11, version=self.advanced)
        last.evidence.delete()
        dataset, report = self.evaluate()
        self.assertFalse(dataset)
        for cause in (
            "inadequate_answer_coverage",
            "gap_under_one_day",
            "different_assessment_version",
            "missing_result_or_evidence",
        ):
            self.assertEqual(report["exclusion_reasons"][cause], 1)

    def test_practice_uses_only_values_known_before_cutoff(self):
        self.opt_in()
        self.result(2)
        self.result(10)
        for practice_day, upload_day, edited_day, duration in [
            (4, 4, 4, 23),
            (5, 11, 11, 100),
            (6, 6, 12, 100),
            (13, 13, 13, 100),
        ]:
            with patch("django.utils.timezone.now", return_value=BASE + timedelta(days=upload_day)):
                log = PracticeLog.objects.create(
                    user_skill=self.tracked,
                    practised_at=BASE + timedelta(days=practice_day),
                    duration_minutes=duration,
                    activity_type="review",
                    notes="Never include this note",
                )
            PracticeLog.objects.filter(pk=log.pk).update(
                updated_at=BASE + timedelta(days=edited_day)
            )
        features, _ = self.evaluate()[0][0]
        self.assertEqual(features["practice_sessions_between"], 1)
        self.assertEqual(features["practice_minutes_between"], 23)
        self.assertEqual(features["days_since_last_recorded_practice"], 6)
        self.assertNotIn("Never include", str(features))

    def test_missing_data_and_no_eligible_rows_are_explicit(self):
        output = StringIO()
        call_command("ml_data_readiness", stdout=output)
        self.assertEqual(json.loads(output.getvalue())["readiness"], "insufficient data")
        self.opt_in()
        self.result(2)
        self.result(10)
        rows, report = self.evaluate()
        self.assertEqual(rows[0][0]["practice_between_status"], "unknown")
        self.assertIsNone(rows[0][0]["practice_minutes_between"])
        self.assertEqual(report["missing_data_rates"]["interval_practice"], 1)
        self.assertNotIn(str(self.owner.pk), json.dumps(report))

    def test_export_manifest_privacy_and_withdrawal_invalidation(self):
        self.opt_in()
        self.result(2)
        self.result(10)
        self.result(2, track=self.foreign)
        self.result(10, track=self.foreign)
        generated = BASE + timedelta(days=20)
        with TemporaryDirectory() as directory, self.settings(BASE_DIR=Path(directory) / "backend"):
            destination = Path(directory) / ".research-exports" / "approved"
            with patch("django.utils.timezone.now", return_value=generated):
                call_command("export_ml_dataset", dry_run=True, stdout=StringIO())
                self.assertFalse(destination.parent.exists())
                with self.assertRaises(CommandError):
                    call_command(
                        "export_ml_dataset",
                        output=str(Path(directory) / "public" / "bad"),
                        stdout=StringIO(),
                    )
                call_command("export_ml_dataset", output=str(destination), stdout=StringIO())
                with self.assertRaises(CommandError):
                    call_command("export_ml_dataset", output=str(destination), stdout=StringIO())
            manifest = json.loads((destination / "manifest.json").read_text())
            self.assertEqual(manifest["summary"]["eligible_pairs"], 1)
            self.assertEqual(manifest["consent_policy"], POLICY_VERSION)
            self.assertEqual(
                set(manifest["sha256"]), {"features.csv", "labels.csv", "dictionary.json"}
            )
            contents = "\n".join(file.read_text(encoding="utf-8") for file in destination.iterdir())
            for forbidden in (
                self.owner.email,
                self.owner.first_name,
                self.other.email,
                str(self.owner.pk),
            ):
                self.assertNotIn(forbidden, contents)
            with (destination / "features.csv").open(newline="") as features:
                rows = list(csv.DictReader(features))
            self.assertEqual(len(rows), 1)
            self.assertNotIn("followup_score", rows[0])
            self.assertEqual(rows[0]["practice_minutes_between"], "")
            call_command("export_ml_dataset", check=str(destination), stdout=StringIO())
            with patch("django.utils.timezone.now", return_value=BASE + timedelta(days=21)):
                record_consent(self.owner, False)
            self.assertEqual(readiness(BASE + timedelta(days=22))["eligible_pairs"], 0)
            with self.assertRaisesMessage(CommandError, "stale"):
                call_command("export_ml_dataset", check=str(destination), stdout=StringIO())

    def test_readiness_admin_permission_and_account_erasure_marker(self):
        client = Client()
        client.force_login(self.owner)
        url = "/admin/research/researchconsentevent/readiness/"
        self.assertEqual(client.get(url).status_code, 302)
        administrator = get_user_model().objects.create_superuser("research-operator@example.com")
        client.force_login(administrator)
        self.assertEqual(client.get(url).status_code, 200)
        self.opt_in(self.other)
        self.other.delete()
        self.assertIsNotNone(ResearchPrivacyMarker.objects.get().invalidated_at)
