from django.db.models import Q

from .models import AssessmentAttempt, QuestionVersion


def assigned_question_ids(snapshot):
    return {row["id"] for row in snapshot.get("questions", [])}


def question_overlap(baseline_snapshot, followup_snapshot):
    followup = assigned_question_ids(followup_snapshot)
    overlap = len(assigned_question_ids(baseline_snapshot) & followup)
    return overlap, len(followup)


def attempt_exposure(attempt):
    version = attempt.assessment_version
    current = version.snapshot["questions"]
    previous = AssessmentAttempt.objects.filter(
        user_id=attempt.user_id, user_skill_id=attempt.user_skill_id
    ).filter(
        Q(started_at__lt=attempt.started_at) | Q(started_at=attempt.started_at, pk__lt=attempt.pk)
    )
    snapshots = (
        previous.values_list("assessment_version__snapshot", flat=True)
        .order_by()
        .iterator(chunk_size=100)
    )
    prior_ids = set()
    for snapshot in snapshots:
        prior_ids.update(assigned_question_ids(snapshot))
    identities = {
        pk: (key, number)
        for pk, key, number in QuestionVersion.objects.filter(
            pk__in=[item["id"] for item in current]
        ).values_list("pk", "question__slug", "version")
    }
    questions = []
    for item in current:
        key, number = identities[item["id"]]
        questions.append(
            {
                "question_version_id": item["id"],
                "question_key": key,
                "version": number,
                "topic": item.get("topic", ""),
                "previously_assigned": item["id"] in prior_ids,
            }
        )
    return {
        "assessment_version_id": version.pk,
        "assessment_version": version.version,
        "difficulty": version.difficulty,
        "grader_version": version.snapshot["grading_version"],
        "assigned_count": len(current),
        "repeated_count": sum(row["previously_assigned"] for row in questions),
        "questions": questions,
    }
