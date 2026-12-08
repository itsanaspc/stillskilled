from datetime import datetime

from .calculation import elapsed_days


def recommend(row, now, parameters):
    if row["archived"]:
        return None
    name = row["skill_name"]
    available = row["assessment_available"]
    baseline = row["baseline"]
    schedule = row["schedule"]
    risk = row["risk"]
    last = row["practice"]["last_at"]

    stale_practice = (
        not last
        or elapsed_days(datetime.fromisoformat(last), now) >= parameters["practice_gap_days"]
    )
    # Prefer a single, actionable priority per tracked skill.
    due = (
        schedule
        and schedule["status"] == "scheduled"
        and schedule["recommended_for"] <= now.date().isoformat()
    )
    if not baseline and available:
        return action(
            3,
            "initial",
            "Complete an initial skill check",
            f"{name} has no qualifying assessment baseline. A sufficiently answered skill check can establish one.",
        )
    if baseline and available and due:
        return action(
            0,
            "reassess",
            "Complete the scheduled reassessment",
            f"Your chosen schedule lists {schedule['recommended_for']}. A new qualifying result can establish a baseline.",
        )
    if (
        baseline
        and available
        and not schedule
        and (
            risk in ("critical", "high")
            or elapsed_days(datetime.fromisoformat(baseline["measured_at"]), now)
            >= parameters["quality_recency_days"]
        )
    ):
        return action(
            1,
            "reassess",
            "Consider a reassessment",
            f"The baseline for {name} is old enough to warrant a new skill check.",
        )
    if risk in ("critical", "high"):
        reason = f"The experimental index for {name} is in the {risk} band."
        if schedule and schedule["status"] == "disabled":
            reason += " Reassessment scheduling is disabled."
        elif schedule and schedule["recommended_for"]:
            reason += f" Your existing reassessment is due {schedule['recommended_for']}."
        if baseline and not baseline["passed"]:
            return action(
                1,
                "review",
                "Review foundational topics",
                reason + " The baseline assessment score was below its pass threshold.",
            )
        return action(
            2,
            "review",
            "Prioritize this skill for review",
            reason + " Use targeted practice to revisit the assessed topics.",
        )
    if stale_practice:
        reason = (
            f"No practice was logged for {name} in the last {parameters['practice_gap_days']} days."
        )
        if not baseline and not available:
            reason += " There is no published assessment for this skill."
        return action(4, "practice", "Plan a practice session", reason)
    return action(
        5,
        "practice",
        "Maintain regular practice",
        f"You have recent practice for {name}. Keep building practice consistency.",
    )


def action(priority, kind, title, reason):
    return {"priority": priority, "kind": kind, "title": title, "reason": reason}
