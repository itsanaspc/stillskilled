import csv
import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from django.conf import settings
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from .consent import POLICY_VERSION
from .dataset import (
    ELIGIBILITY_VERSION,
    FEATURE_FIELDS,
    LABEL_FIELDS,
    SCHEMA_VERSION,
    Readiness,
    build_dataset,
)
from .models import ResearchConsentEvent, ResearchPrivacyMarker


def export_destination(value):
    root = settings.BASE_DIR.parent.resolve() / ".research-exports"
    target = Path(value).absolute()
    if (
        root.resolve() != root
        or ".." in target.parts
        or target.parent.resolve() != root
        or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", target.name)
    ):
        raise ValueError("Use a named direct child of the private .research-exports directory.")
    destination = root / target.name
    if destination.resolve() != destination:
        raise ValueError("Linked export destinations are not allowed.")
    return destination


def withdrawals_since(generated):
    return (
        ResearchPrivacyMarker.objects.filter(invalidated_at__gte=generated).exists()
        or ResearchConsentEvent.objects.filter(
            participating=False, recorded_at__gte=generated
        ).exists()
    )


def readiness(now, skill=None):
    report = Readiness()
    for _ in build_dataset(now, report, skill):
        pass
    return report.report()


def write_json(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as output:
        json.dump(value, output, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
        output.write("\n")


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def export_dataset(path, now, skill=None):
    if path.exists():
        raise ValueError("The destination already exists. Choose a new export directory.")
    path.parent.mkdir(mode=0o700, parents=False, exist_ok=True)
    report = Readiness()
    with TemporaryDirectory(prefix="building-", dir=path.parent) as directory:
        package = Path(directory) / "dataset"
        package.mkdir(mode=0o700)
        features_path, labels_path = package / "features.csv", package / "labels.csv"
        with (
            features_path.open("x", encoding="utf-8", newline="") as features_file,
            labels_path.open("x", encoding="utf-8", newline="") as labels_file,
        ):
            features_csv = csv.DictWriter(features_file, fieldnames=FEATURE_FIELDS)
            labels_csv = csv.DictWriter(labels_file, fieldnames=LABEL_FIELDS)
            features_csv.writeheader()
            labels_csv.writeheader()
            for features, label in build_dataset(now, report, skill):
                features_csv.writerow(features)
                labels_csv.writerow(label)
        write_json(
            package / "dictionary.json",
            {"features.csv": FEATURE_FIELDS, "labels.csv": LABEL_FIELDS},
        )
        manifest = {
            "schema_version": SCHEMA_VERSION,
            "eligibility_version": ELIGIBILITY_VERSION,
            "consent_policy": POLICY_VERSION,
            "generated_at": now.isoformat(),
            "filters": {"catalogue_skill": skill},
            "summary": report.report(),
            "sha256": {file.name: digest(file) for file in package.iterdir()},
        }
        write_json(package / "manifest.json", manifest)
        if withdrawals_since(now):
            raise ValueError("Research consent changed during generation. Run a fresh export.")
        if path.exists():
            raise ValueError("The destination already exists. Choose a new export directory.")
        package.rename(path)
    return report.report()


def require_current_export(manifest):
    generated = parse_datetime(manifest["generated_at"])
    if generated is None or timezone.is_naive(generated) or generated > timezone.now():
        raise ValueError("Invalid generation timestamp in export manifest.")
    if manifest["consent_policy"] != POLICY_VERSION or withdrawals_since(generated):
        raise ValueError(
            "Export is stale after a consent change. Stop use, delete copies, and regenerate."
        )
    if (
        manifest["schema_version"] != SCHEMA_VERSION
        or manifest["eligibility_version"] != ELIGIBILITY_VERSION
    ):
        raise ValueError("Export uses a different schema or eligibility policy. Regenerate.")
    return generated


def check_export(path):
    manifest_file = path / "manifest.json"
    if manifest_file.resolve() != manifest_file:
        raise ValueError("Linked manifests are not allowed.")
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    require_current_export(manifest)
    for name in ("features.csv", "labels.csv", "dictionary.json"):
        file = path / name
        if file.resolve() != file or digest(file) != manifest["sha256"][name]:
            raise ValueError("Export file integrity check failed.")
