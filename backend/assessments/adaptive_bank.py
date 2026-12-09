from collections import defaultdict
from pathlib import Path

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.text import slugify

from skills.models import Skill, normalize_name

from .adaptive_models import AdaptiveBankItem
from .adaptive_policy import policy_for, sufficient
from .adaptive_sessions import published_pool
from .expanded_bank import read_bank
from .grading import compile_question, normalize_text
from .models import Difficulty, Question, QuestionOption, QuestionVersion

BANK_FILE = Path(__file__).parent / "bank" / "phase65.txt"
PREFIX = "phase65-"


def source_questions():
    seen, prompts, groups = set(), set(), {}
    for form in read_bank(BANK_FILE.read_text(encoding="utf-8")):
        if (
            form.level not in Difficulty.values
            or not form.subject.strip()
            or len(form.subject) > 80
        ):
            raise ValidationError(f"Invalid adaptive difficulty: {form.level}.")
        for item in form.items:
            slug = f"{PREFIX}{form.subject_key}-{item.key}"
            fields = item.fields(form.level)
            fingerprint = normalize_text(item.prompt, False)
            if (
                len(slug) > 100
                or slug != slugify(slug)
                or slug in seen
                or fingerprint in prompts
                or not item.topic.strip()
                or len(item.topic) > 80
                or not item.objective.strip()
                or len(item.objective) > 220
            ):
                raise ValidationError(
                    f"Invalid adaptive item identity, metadata or prompt: {slug}."
                )
            seen.add(slug)
            prompts.add(fingerprint)
            options = item.option_fields()
            compile_question(
                QuestionVersion(**fields),
                options=[QuestionOption(pk=row["position"], **row) for row in options],
            )
            groups.setdefault((form.subject, form.skill), []).append((slug, fields, options))
    if not groups:
        raise ValidationError("The adaptive source is empty.")
    for skill, items in groups.items():
        questions = [fields for _, fields, _ in items]
        if not sufficient(questions, policy_for(questions)):
            raise ValidationError(f"{skill}: insufficient topic or difficulty coverage.")
    return groups


@transaction.atomic
def seed_and_audit(*, check=False):
    groups = source_questions()
    existing = defaultdict(set)
    for slug, content in QuestionVersion.objects.values_list("question__slug", "content"):
        existing[normalize_text(content, False)].add(slug)
    created = 0
    counts = {}
    for (subject, name), items in sorted(groups.items()):
        skill = (
            Skill.objects.select_for_update()
            .filter(
                source=Skill.Source.SYSTEM,
                normalized_name=normalize_name(name),
            )
            .first()
        )
        if skill is None:
            raise ValidationError(f"Missing system skill {name!r}. Seed the skill catalogue first.")
        for slug, fields, options in items:
            fingerprint = normalize_text(fields["content"], False)
            if existing[fingerprint] - {slug}:
                raise ValidationError(f"{slug}: prompt duplicates another question.")
            version = QuestionVersion.objects.filter(question__slug=slug, version=1).first()
            if version is None:
                if check:
                    raise ValidationError(f"{slug}: expected published version is missing.")
                identity = Question.objects.create(slug=slug)
                version = QuestionVersion.objects.create(question=identity, version=1, **fields)
                QuestionOption.objects.bulk_create(
                    [QuestionOption(question_version=version, **row) for row in options]
                )
                compile_question(version)
                QuestionVersion.objects.filter(pk=version.pk).update(is_locked=True)
                AdaptiveBankItem.objects.create(
                    skill=skill,
                    subject=subject,
                    question_version=version,
                    published=True,
                    review_status=AdaptiveBankItem.Review.AUTHOR_CHECKED,
                )
                created += 1
            elif (
                not version.is_locked
                or any(getattr(version, field) != value for field, value in fields.items())
                or list(version.options.values("position", "content", "is_correct")) != options
                or not AdaptiveBankItem.objects.filter(
                    skill=skill, subject=subject, question_version=version
                ).exists()
            ):
                raise ValidationError(f"{slug}: version 1 differs from its published source.")
        pool = published_pool(skill.pk)
        policy = policy_for(pool)
        counts[subject] = {
            "tracked_skill": name,
            "eligible": len(pool),
            "available": sufficient(pool, policy),
            "required_topics": policy["required_topics"],
            "difficulty": {
                level: sum(q["difficulty"] == level for q in pool) for level in Difficulty.values
            },
        }
    return {"created": created, "subjects": counts}
