from datetime import timedelta

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from assessments.models import AssessmentAttempt
from practice.models import PracticeLog
from research.consent import POLICY_VERSION, current_event
from research.dataset import MINIMUM_GAP, completions, days, observation_reason, practice_features
from research.models import ModelExperiment
from research.pipeline.contracts import PRIMARY_TARGET, PipelineError, engineer_features
from research.pipeline.ingestion import parse_json

from .numeric_artifact import predict_numeric
from .registry import LIVE_ORIGIN, invalidate_stale, privacy_lock, verified_lineage, verify_record
from .training import scope_key

CLOSED_TEXT = "Predictive assessment estimates are not available yet."


def unavailable(reason):
    return {"status": "unavailable", "reason": reason, "message": CLOSED_TEXT, "prediction": None}


def eligible_features(track, attempt, now):
    consent = current_event(track.user)
    if (
        not consent
        or not consent.participating
        or consent.policy_version != POLICY_VERSION
        or track.user.is_staff
        or not track.user.is_active
        or track.user.email.lower().endswith(".invalid")
    ):
        raise PipelineError("current_consent_required")
    cutoff = attempt.started_at
    version = attempt.assessment_version
    if (
        track.is_archived
        or track.skill.source != "system"
        or attempt.status != AssessmentAttempt.Status.IN_PROGRESS
        or attempt.submitted_at is not None
        or not consent.recorded_at
        <= cutoff
        <= now
        < min(attempt.expires_at, cutoff + timedelta(hours=2))
        or not version.published_at
        or version.published_at > cutoff
        or version.assessment.skill_id != track.skill_id
    ):
        raise PipelineError("eligible_open_attempt_required")
    history = completions({track.user_id}, cutoff, track.skill_id).filter(user_skill=track)
    baseline = None
    for observed in history.iterator(chunk_size=100):
        if observation_reason(observed, consent.recorded_at) is None:
            baseline = observed
    if (
        baseline is None
        or baseline.assessment_version_id != version.pk
        or baseline.result.grading_version != version.snapshot.get("grading_version")
        or baseline.result.grading_method != "deterministic"
        or cutoff - baseline.completed_at < MINIMUM_GAP
    ):
        raise PipelineError("comparable_baseline_required")
    practice = practice_features(
        PracticeLog.objects.filter(
            user_skill=track,
            practised_at__gte=consent.recorded_at,
            practised_at__lt=cutoff,
            created_at__lt=cutoff,
            updated_at__lt=cutoff,
        )
        .values("practised_at", "created_at", "updated_at", "duration_minutes")
        .iterator(),
        consent.recorded_at,
        baseline.completed_at,
        cutoff,
    )
    return {
        "catalogue_skill": track.skill_id,
        "assessment_version": version.pk,
        "grading_method": baseline.result.grading_method,
        "grading_version": baseline.result.grading_version,
        "difficulty": version.difficulty,
        "baseline_score": float(baseline.result.percentage),
        "baseline_answered": baseline.answered,
        "baseline_questions": len(version.snapshot["questions"]),
        "elapsed_days": days(cutoff - baseline.completed_at),
        **practice,
    }


def within_scope(features, scope):
    return any(
        group["key"] == list(scope_key(features))
        and group["elapsed"][0] <= features["elapsed_days"] <= group["elapsed"][1]
        and group["baseline"][0] <= features["baseline_score"] <= group["baseline"][1]
        for group in scope
    )


def prediction_for(track, attempt_id):
    attempt = None
    if attempt_id is not None:
        attempt = get_object_or_404(
            AssessmentAttempt.objects.select_related("assessment_version__assessment"),
            pk=attempt_id,
            user_skill=track,
            user_id=track.user_id,
        )
    invalidate_stale()
    with transaction.atomic():
        marker = privacy_lock()
        registered = ModelExperiment.objects.filter(status=ModelExperiment.Status.APPROVED).first()
        if not registered or (
            marker.invalidated_at and marker.invalidated_at >= registered.source_exported_at
        ):
            return unavailable("no_approved_model")
        if attempt is None:
            return unavailable("eligible_open_attempt_required")
        track.refresh_from_db()
        attempt = (
            AssessmentAttempt.objects.select_for_update(of=("self",))
            .select_related("assessment_version__assessment")
            .get(pk=attempt.pk)
        )
        # Read cutoff observations only after confirming an owned open attempt.
        try:
            features = eligible_features(track, attempt, timezone.now())
        except PipelineError as error:
            return unavailable(str(error))
        try:
            manifest, files = verify_record(registered)
            if manifest.get("origin") != LIVE_ORIGIN or not (
                manifest.get("test_confirmation") or {}
            ).get("passed_confirmation"):
                return unavailable("model_unverified")
            if not within_scope(features, manifest.get("scope", [])):
                return unavailable("outside_observed_scope")
            verified_lineage(manifest)
            raw = predict_numeric(parse_json(files["model.json"]), engineer_features(features))
        except (ValueError, OSError, KeyError, TypeError):
            return unavailable("model_unverified")
        return {
            "status": "available",
            "prediction": {
                "target": PRIMARY_TARGET,
                "raw_assessment_score": raw,
                "bounded_assessment_score": min(100, max(0, raw)),
                "model_version": registered.model_version,
                "experimental": True,
            },
        }
