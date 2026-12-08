import unicodedata
from decimal import ROUND_HALF_UP, Decimal

from django.core.exceptions import ValidationError
from rest_framework.exceptions import ValidationError as InputError

from .models import QuestionVersion

GRADING_METHOD = "deterministic"
GRADING_VERSION = 1
MAX_ANSWER_LENGTH = 300


def normalize_text(text, case_sensitive):
    normalized = " ".join(unicodedata.normalize("NFKC", text).split())
    return normalized if case_sensitive else normalized.casefold()


def compile_question(question, *, options=None):
    kind = question.kind
    options = list(question.options.all()) if options is None else options
    if (
        not question.content.strip()
        or not question.explanation.strip()
        or not question.practice_topic.strip()
    ):
        raise ValidationError("Questions require content, an explanation and a practice topic.")
    if kind not in QuestionVersion.Kind.values:
        raise ValidationError("Unsupported question type.")
    if kind == QuestionVersion.Kind.SHORT:
        rubric = question.rubric
        if not isinstance(rubric, dict) or set(rubric) - {"accepted", "case_sensitive"} or options:
            raise ValidationError("Short answers require an exact-answer rubric and no options.")
        accepted = rubric.get("accepted")
        case_sensitive = rubric.get("case_sensitive", False)
        if (
            type(case_sensitive) is not bool
            or not isinstance(accepted, list)
            or not 1 <= len(accepted) <= 20
            or any(
                not isinstance(value, str)
                or len(value) > MAX_ANSWER_LENGTH
                or any(char == "\x00" or "\ud800" <= char <= "\udfff" for char in value)
                or not normalize_text(value, case_sensitive)
                for value in accepted
            )
        ):
            raise ValidationError(
                "Provide 1–20 bounded accepted short answers and a boolean case policy."
            )
        rule = {
            "mode": "exact",
            "case_sensitive": case_sensitive,
            "expected": [normalize_text(value, case_sensitive) for value in accepted],
        }
        if len(set(rule["expected"])) != len(accepted):
            raise ValidationError("Accepted answers must be distinct after normalization.")
    else:
        correct = [option.pk for option in options if option.is_correct]
        if (
            question.rubric
            or not 2 <= len(options) <= 10
            or any(
                not option.content.strip() or len(option.content) > 400 or "\x00" in option.content
                for option in options
            )
            or len({normalize_text(option.content, False) for option in options}) != len(options)
        ):
            raise ValidationError(
                "Choice questions require 2–10 distinct options and an empty rubric."
            )
        if kind == QuestionVersion.Kind.BOOLEAN and {
            option.content.strip().casefold() for option in options
        } != {"true", "false"}:
            raise ValidationError("True/false questions require exactly those two options.")
        if kind == QuestionVersion.Kind.MULTIPLE:
            if not 2 <= len(correct) < len(options):
                raise ValidationError(
                    "Multiple-choice questions require multiple correct options and a distractor."
                )
            rule = {"mode": "multiple", "expected": correct}
        else:
            if len(correct) != 1:
                raise ValidationError(
                    "Single-response questions require exactly one correct option."
                )
            rule = {"mode": "single", "expected": correct[0]}

    return {
        "id": question.pk,
        "kind": kind,
        "content": question.content,
        "difficulty": question.difficulty,
        "marks": question.marks,
        "options": [{"id": option.pk, "content": option.content} for option in options],
        "rule": rule,
        "explanation": question.explanation,
        "practice_topic": question.practice_topic,
        "topic": question.topic,
        "subtopic": question.subtopic,
        "learning_objective": question.learning_objective,
    }


def public_question(question):
    return {
        field: question[field]
        for field in ("id", "kind", "content", "difficulty", "marks", "options")
    }


def validate_answer(question, answer):
    if answer is None:
        return
    mode = question["rule"]["mode"]
    if mode == "exact":
        if (
            not isinstance(answer, str)
            or len(answer) > MAX_ANSWER_LENGTH
            or any(character == "\x00" or "\ud800" <= character <= "\udfff" for character in answer)
        ):
            raise InputError({"responses": "Enter valid short-answer text up to 300 characters."})
        return
    allowed = {option["id"] for option in question["options"]}
    if mode == "single":
        if type(answer) is not int or answer not in allowed:
            raise InputError({"responses": "Choose one option belonging to the question."})
    elif (
        not isinstance(answer, list)
        or not 1 <= len(answer) <= len(allowed)
        or any(type(option) is not int or option not in allowed for option in answer)
        or len(set(answer)) != len(answer)
    ):
        raise InputError({"responses": "Select distinct options belonging to the question."})


def grade_v1(question, answer):
    if answer is None or answer == "":
        return 0, "Unanswered."
    rule = question["rule"]
    mode = rule["mode"]
    if mode == "exact":
        correct = normalize_text(answer, rule["case_sensitive"]) in rule["expected"]
    elif mode == "multiple":
        correct = set(answer) == set(rule["expected"])
    else:
        correct = answer == rule["expected"]
    return (question["marks"], "Correct.") if correct else (0, "Review this topic.")


GRADERS = {1: grade_v1}


def percentage(earned, maximum):
    return (Decimal(earned) * 100 / maximum).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
