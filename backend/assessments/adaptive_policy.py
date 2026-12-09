from collections import Counter

from django.conf import settings

from .grading import GRADERS, GRADING_VERSION
from .models import Difficulty

LEVELS = tuple(Difficulty.values)
POLICY_VERSION = "adaptive-v1"
DEFAULTS = {"minimum": 8, "maximum": 12, "duration_minutes": 20}
REQUIRED_TOPIC_COUNT = 4
MIN_PER_LEVEL = 2
MIN_ITEMS_PER_TOPIC = 2
LIMITATIONS = (
    "The observed percentage describes the questions assigned in this attempt. "
    "Adaptive and standard percentages are not equivalent measurements. "
    "This experimental skill check does not estimate ability or establish mastery."
)


def policy_for(pool):
    limits = {**DEFAULTS, **getattr(settings, "ADAPTIVE_ASSESSMENT_LIMITS", {})}
    minimum, maximum, minutes = (limits[k] for k in DEFAULTS)
    if not REQUIRED_TOPIC_COUNT <= minimum <= maximum <= 40 or not 1 <= minutes <= 120:
        raise ValueError("Invalid adaptive assessment limits.")
    topics = Counter(q["topic"] for q in pool)
    eligible_topics = sorted(topics, key=lambda topic: (-topics[topic], topic))
    return {
        **limits,
        "version": POLICY_VERSION,
        "grading_version": GRADING_VERSION,
        "partial_credit": "proper-subset-v1",
        "required_topics": eligible_topics[:REQUIRED_TOPIC_COUNT],
    }


def sufficient(pool, policy):
    topics = Counter(q["topic"] for q in pool)
    levels = Counter(q["difficulty"] for q in pool)
    return (
        len(pool) >= policy["maximum"]
        and len(policy["required_topics"]) == REQUIRED_TOPIC_COUNT
        and all(topics[topic] >= MIN_ITEMS_PER_TOPIC for topic in policy["required_topics"])
        and all(levels[level] >= MIN_PER_LEVEL for level in LEVELS)
    )


def grade(policy, question, answer):
    marks, _ = GRADERS[policy["grading_version"]](question, answer)
    if (
        answer
        and policy["partial_credit"] == "proper-subset-v1"
        and question["rule"]["mode"] == "multiple"
    ):
        if set(answer) < set(question["rule"]["expected"]):
            return question["marks"] // 2
    return marks


def target_level(start_level, answered):
    """Require two consecutive full-credit or two zero-credit answers per change."""
    level = LEVELS.index(start_level)
    previous = 0
    for marks, maximum in answered:
        signal = 1 if marks == maximum else -1 if marks == 0 else 0
        if signal and signal == previous:
            level = min(len(LEVELS) - 1, max(0, level + signal))
            previous = 0
        else:
            previous = signal
    return LEVELS[level]


def select_v1(pool, required, assigned, covered, exposure, target):
    remaining = [q for q in pool if q["identity"] not in assigned]
    missing = set(required) - set(covered)
    if not remaining or missing - {q["topic"] for q in remaining}:
        return None
    target_index = LEVELS.index(target)

    def rank(question):
        return (
            question["topic"] not in missing,
            abs(LEVELS.index(question["difficulty"]) - target_index),
            exposure.get(question["identity"], 0),
            covered.get(question["topic"], 0),
            question["identity"],
        )

    chosen = min(remaining, key=rank)
    return chosen, {
        "target_difficulty": target,
        "selected_difficulty": chosen["difficulty"],
        "coverage_priority": chosen["topic"] in missing,
        "difficulty_fallback": chosen["difficulty"] != target,
        "prior_assignments": exposure.get(chosen["identity"], 0),
    }


SELECTORS = {POLICY_VERSION: select_v1}
