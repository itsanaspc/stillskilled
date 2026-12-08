from datetime import datetime

from django.db import transaction
from django.utils import timezone

from .calculation import as_utc, classify, elapsed_days, estimate
from .models import RetentionConfiguration, SkillRetentionSnapshot
from .recommendations import recommend
from .selectors import (
    assessment_context,
    practice_context,
    schedule_context,
    tracks_with_availability,
)

BATCH_SIZE = 100


def iso(value):
    return value.isoformat() if value else None


def baseline_details(evidence):
    result = evidence.assessment_result
    version = result.attempt.assessment_version
    return {
        "evidence_id": evidence.pk,
        "result_id": result.pk,
        "attempt_id": result.attempt_id,
        "assessment_id": version.assessment_id,
        "assessment_version_id": version.pk,
        "version": version.version,
        "title": version.title,
        "scope": version.snapshot["scope"],
        "difficulty": version.difficulty,
        "grading_method": result.grading_method,
        "grading_version": result.grading_version,
        "measured_at": iso(as_utc(evidence.measured_at)),
        "score": float(result.percentage),
        "passed": result.passed,
        "questions": evidence.question_count,
        "answered": evidence.answered_count,
    }


def evidence_quality(baseline, cohort, parameters):
    if not baseline:
        return (
            "insufficient",
            0,
            0,
            0,
            "No qualifying server-graded assessment baseline is available.",
        )
    if cohort is None:
        return "limited", 1, 0, 0, "Comparable evidence was unavailable during this calculation."
    first = cohort["first_recent"]
    span = elapsed_days(first, datetime.fromisoformat(baseline["measured_at"])) if first else 0
    complete = baseline["answered"] == baseline["questions"]
    if (
        complete
        and baseline["questions"] >= 3
        and cohort["recent"] >= parameters["quality_min_attempts"]
        and span >= parameters["quality_min_span_days"]
    ):
        quality, reason = (
            "stronger",
            "Recent comparable attempts span the required period and the baseline covers every question.",
        )
    else:
        quality, reason = (
            "limited",
            "The baseline is usable, with limited recency, repeat coverage, or question coverage.",
        )
    return quality, cohort["comparable"], cohort["recent"], int(span), reason


def risk_explanation(risk, parameters):
    if risk == "unknown":
        return "A qualifying assessment baseline is needed before risk can be estimated."
    bands = {
        "low": f"{parameters['low_threshold']} to 100",
        "moderate": f"{parameters['moderate_threshold']} to below {parameters['low_threshold']}",
        "high": f"{parameters['high_threshold']} to below {parameters['moderate_threshold']}",
        "critical": f"below {parameters['high_threshold']}",
    }
    return f"The index falls in the experimental {risk} band ({bands[risk]})."


def evaluate(tracks, config, now):
    now = as_utc(now)
    tracks = list(tracks)
    active_ids = [track.pk for track in tracks if not track.is_archived]
    parameters = config.parameters()
    sources, assessed, cohorts, repeated_exposure = (
        assessment_context(active_ids, now, parameters) if active_ids else ({}, {}, {}, set())
    )
    practice = practice_context(active_ids, now) if active_ids else {}
    schedules = schedule_context(active_ids) if active_ids else {}
    for track in tracks:
        evidence = sources.get(track.pk)
        baseline = baseline_details(evidence) if evidence else None
        cohort = (
            cohorts.get(
                (
                    track.pk,
                    baseline["assessment_version_id"],
                    baseline["grading_method"],
                    baseline["grading_version"],
                )
            )
            if baseline
            else None
        )
        quality, comparable, recent, span, quality_reason = evidence_quality(
            baseline, cohort, parameters
        )
        index = (
            estimate(elapsed_days(evidence.measured_at, now), parameters["half_life_days"])
            if evidence
            else None
        )
        risk = classify(
            index,
            parameters["low_threshold"],
            parameters["moderate_threshold"],
            parameters["high_threshold"],
        )
        activity = practice.get(
            track.pk,
            {"last_at": None, "total_minutes": 0, "recent_sessions": 0, "recent_active_days": 0},
        )
        entry = schedules.get(track.pk)
        row = {
            "user_skill": track.pk,
            "catalogue_skill": track.skill_id,
            "skill_name": track.skill.name,
            "archived": track.is_archived,
            "assessment_available": not track.is_archived and track.assessment_available,
            "last_assessed_at": iso(assessed.get(track.pk)),
            "calculated_at": iso(now),
            "algorithm": config.algorithm,
            "configuration": config.version,
            "parameters": parameters,
            "index": float(index) if index is not None else None,
            "risk": risk,
            "risk_reason": "This skill is archived. Saved history remains available."
            if track.is_archived
            else risk_explanation(risk, parameters),
            "quality": quality,
            "quality_reason": quality_reason,
            "observations": {
                "comparable_attempts": comparable,
                "recent_comparable_attempts": recent,
                "recent_span_days": span,
                "repeated_question_exposure": track.pk in repeated_exposure,
            },
            "baseline": baseline,
            "practice": {**activity, "last_at": iso(activity["last_at"])},
            "schedule": {
                "status": entry.status,
                "interval_days": entry.interval_days,
                "recommended_for": iso(entry.recommended_for),
            }
            if entry
            else None,
        }
        row["recommendation"] = recommend(row, now, parameters)
        yield row


def evaluated_batches(tracks, config, now):
    last_id = 0
    while True:
        batch = list(
            tracks_with_availability(tracks.filter(pk__gt=last_id).order_by("pk"))[:BATCH_SIZE]
        )
        if not batch:
            return
        yield from evaluate(batch, config, now)
        last_id = batch[-1].pk


@transaction.atomic
def store_batch(tracks, ids, config, now, *, dry_run=False):
    now = as_utc(now)
    tracks = tracks_with_availability(tracks.filter(pk__in=ids).order_by("pk"))
    if not dry_run:
        tracks = tracks.select_for_update(of=("self",))
    rows = list(tracks)
    existing = set(
        SkillRetentionSnapshot.objects.filter(
            user_skill_id__in=[track.pk for track in rows],
            calculation_day=now.date(),
        ).values_list("user_skill_id", flat=True)
    )
    pending = [track for track in rows if track.pk not in existing]
    if not dry_run:
        snapshots = [
            SkillRetentionSnapshot(
                user_skill_id=row["user_skill"],
                baseline_evidence_id=row["baseline"]["evidence_id"] if row["baseline"] else None,
                configuration=config,
                calculation_day=now.date(),
                calculated_at=now,
                index=row["index"],
                risk=row["risk"],
                quality=row["quality"],
                parameters=row["parameters"],
                inputs={
                    key: row[key]
                    for key in (
                        "baseline",
                        "practice",
                        "schedule",
                        "observations",
                        "last_assessed_at",
                        "assessment_available",
                        "recommendation",
                        "risk_reason",
                        "quality_reason",
                        "algorithm",
                    )
                },
            )
            for row in evaluate(pending, config, now)
        ]
        SkillRetentionSnapshot.objects.bulk_create(snapshots)
    return len(pending), len(existing)


def refresh(tracks, *, dry_run=False, batch_size=BATCH_SIZE, now=None):
    now = as_utc(now or timezone.now())
    config = RetentionConfiguration.objects.first()
    created, skipped, last_id = 0, 0, 0
    while ids := list(
        tracks.filter(pk__gt=last_id).order_by("pk").values_list("pk", flat=True)[:batch_size]
    ):
        pending, existing = store_batch(tracks, ids, config, now, dry_run=dry_run)
        created += pending
        skipped += existing
        last_id = ids[-1]
    return created, skipped
