from hmac import compare_digest
from pathlib import Path
from uuid import UUID

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac

from research.consent import POLICY_VERSION
from research.dataset import ELIGIBILITY_VERSION
from research.exports import export_destination, readiness
from research.models import ModelExperiment, ResearchPrivacyMarker
from research.pipeline.artifacts import canonical
from research.pipeline.contracts import (
    FEATURE_VERSION,
    PREPROCESSING_VERSION,
    PRIMARY_TARGET,
    PipelineError,
)
from research.pipeline.ingestion import read_manifest, verified_files

from .inputs import verify_training_inputs
from .numeric_artifact import ARTIFACT_FORMAT

MANIFEST_FORMAT = "stillskilled-experiment-v1"
LIVE_ORIGIN = "consented_postgresql_research"


def sign_manifest(data):
    return salted_hmac(
        "stillskilled.research.experiment.v1", canonical(data), algorithm="sha256"
    ).hexdigest()


def named_directory(name):
    return export_destination(Path(settings.BASE_DIR).parent / ".research-exports" / name)


def privacy_lock():
    return ResearchPrivacyMarker.objects.select_for_update().get(pk=1)


def invalidate_stale():
    marker = ResearchPrivacyMarker.objects.get(pk=1).invalidated_at
    if marker:
        ModelExperiment.objects.filter(source_exported_at__lte=marker).exclude(
            status=ModelExperiment.Status.INVALIDATED,
        ).update(status=ModelExperiment.Status.INVALIDATED, updated_at=timezone.now())


def find_experiment(identifier):
    try:
        key = UUID(str(identifier))
    except ValueError as error:
        raise PipelineError("Unknown experiment identifier.") from error
    record = ModelExperiment.objects.filter(pk=key).first()
    if record is None:
        raise PipelineError("Unknown experiment identifier.")
    return record


def verify_record(record):
    path = named_directory(record.directory)
    manifest, checksum = read_manifest(path)
    supplied = manifest.pop("signature", None)
    if (
        checksum != record.manifest_sha256
        or not isinstance(supplied, str)
        or not compare_digest(supplied, sign_manifest(manifest))
    ):
        raise PipelineError("Experiment manifest authentication failed.")
    if (
        manifest.get("format") != MANIFEST_FORMAT
        or manifest.get("experiment_id") != str(record.pk)
        or manifest.get("prepared_dataset_id") != record.prepared_dataset_id
        or manifest.get("source_exported_at") != record.source_exported_at.isoformat()
        or manifest.get("model_version", "") != record.model_version
        or manifest.get("protocol") != record.protocol
        or manifest.get("algorithm", "") != record.algorithm
        or manifest.get("feature_schema") != FEATURE_VERSION
        or manifest.get("preprocessing_version") != PREPROCESSING_VERSION
        or manifest.get("eligibility_policy") != ELIGIBILITY_VERSION
        or manifest.get("consent_policy") != POLICY_VERSION
        or manifest.get("prediction_target") != PRIMARY_TARGET
        or manifest.get("artifact_format") != ARTIFACT_FORMAT
    ):
        raise PipelineError("Experiment metadata is incompatible.")
    files = verified_files(path, manifest, ("model.json",) if record.model_version else ())
    if record.model_version and manifest["sha256"]["model.json"] != record.model_version:
        raise PipelineError("Model checksum does not match the registered version.")
    return manifest, files


def verified_lineage(manifest):
    data = verify_training_inputs(
        named_directory(manifest["prepared_directory"]),
        named_directory(manifest["source_directory"]),
        manifest["protocol"],
    )
    if (
        data.manifest["dataset_id"] != manifest["prepared_dataset_id"]
        or data.source.source_checksum != manifest["source_manifest_sha256"]
    ):
        raise PipelineError("Registered dataset lineage has changed.")
    return data


def authorized_operator(actor):
    if not actor or not actor.is_active or not actor.is_staff or not actor.is_superuser:
        raise PipelineError("An active platform administrator is required.")


def promotable(record, manifest):
    return (
        record.status == ModelExperiment.Status.EVALUATED
        and bool(record.model_version)
        and manifest.get("origin") == LIVE_ORIGIN
        and manifest.get("leakage_audit") == "passed"
        and bool(manifest.get("limitations"))
        and bool(manifest.get("validation", {}).get("eligible_for_confirmation"))
        and bool((manifest.get("test_confirmation") or {}).get("passed_confirmation"))
    )


def approve(identifier, actor, note):
    authorized_operator(actor)
    if not 15 <= len(note.strip()) <= 500:
        raise PipelineError(
            "Provide an approval note of 15–500 characters covering scope and limitations."
        )
    invalidate_stale()
    with transaction.atomic():
        marker = privacy_lock()
        record = find_experiment(identifier)
        if marker.invalidated_at and marker.invalidated_at >= record.source_exported_at:
            raise PipelineError("The experiment has been invalidated by a consent change.")
        manifest, _ = verify_record(record)
        if not promotable(record, manifest):
            raise PipelineError("The experiment is not eligible for approval.")
        verified_lineage(manifest)
        if ModelExperiment.objects.filter(status=ModelExperiment.Status.APPROVED).exists():
            raise PipelineError(
                "Retire or invalidate the currently approved model before approving another."
            )
        record.status = ModelExperiment.Status.APPROVED
        record.approved_at = timezone.now()
        record.approved_by = actor
        record.review_note = note.strip()
        record.save(
            update_fields=("status", "approved_at", "approved_by", "review_note", "updated_at")
        )
        return record


@transaction.atomic
def change_status(identifier, actor, *, retire=False):
    authorized_operator(actor)
    privacy_lock()
    invalidate_stale()
    record = find_experiment(identifier)
    if record.status != ModelExperiment.Status.INVALIDATED:
        record.status = (
            ModelExperiment.Status.RETIRED if retire else ModelExperiment.Status.INVALIDATED
        )
        record.save(update_fields=("status", "updated_at"))
    return record


def public_record(record):
    return {
        "experiment_id": str(record.pk),
        "model_version": record.model_version or None,
        "algorithm": record.algorithm or None,
        "prepared_dataset_id": record.prepared_dataset_id,
        "protocol": record.protocol,
        "status": record.status,
        "trained_at": record.created_at.isoformat(),
        "approved_at": record.approved_at.isoformat() if record.approved_at else None,
    }


def status_report():
    invalidate_stale()
    counts = {
        state: ModelExperiment.objects.filter(status=state).count()
        for state in ModelExperiment.Status.values
    }
    source = readiness(timezone.now())
    approved = ModelExperiment.objects.filter(status=ModelExperiment.Status.APPROVED).first()
    available = False
    if approved:
        try:
            manifest, _ = verify_record(approved)
            if manifest.get("origin") == LIVE_ORIGIN:
                verified_lineage(manifest)
                available = True
        except (ValueError, OSError, KeyError, TypeError):
            pass
    return {
        "eligible_pairs": source["eligible_pairs"],
        "consenting_participants": source["consenting_participants"],
        "training_readiness": "no_data"
        if source["eligible_pairs"] == 0
        else "verify_prepared_package",
        "approved_models": counts[ModelExperiment.Status.APPROVED],
        "prediction_availability": "approved_experimental_model" if available else "unavailable",
        "registry_counts": counts,
    }
