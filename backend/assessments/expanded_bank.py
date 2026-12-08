from dataclasses import dataclass
from pathlib import Path

from django.core.exceptions import ValidationError
from django.db import transaction

from skills.models import Skill, SkillCategory, normalize_name

from .grading import compile_question, normalize_text
from .models import (
    Assessment,
    AssessmentItem,
    AssessmentVersion,
    Difficulty,
    Question,
    QuestionOption,
    QuestionVersion,
)
from .publishing import publish

BANK_FILE = Path(__file__).parent / "bank" / "phase61.txt"
PREFIX = "phase61-"
SUBJECT_KEYS = frozenset(
    {
        "python",
        "javascript",
        "sql",
        "linux",
        "networking",
        "cyber-fundamentals",
        "git",
        "html-css",
        "docker",
        "rest",
        "data-structures",
        "software-engineering",
        "incident-response",
        "web-security",
        "database-management",
    }
)
NEW_SKILLS = {
    "HTML and CSS": ("software-engineering", "Structure and style accessible web interfaces."),
    "Data Structures": ("programming", "Select and apply common data structures."),
}


@dataclass(frozen=True)
class Item:
    key: str
    topic: str
    kind: str
    objective: str
    prompt: str
    options: tuple[str, ...]
    answers: tuple[str, ...]
    explanation: str

    def fields(self, difficulty):
        short = self.kind == QuestionVersion.Kind.SHORT
        return {
            "kind": self.kind,
            "content": self.prompt,
            "difficulty": difficulty,
            "marks": 2 if self.kind == QuestionVersion.Kind.MULTIPLE else 1,
            "explanation": self.explanation,
            "practice_topic": self.topic,
            "topic": self.topic,
            "learning_objective": self.objective,
            "rubric": {"accepted": list(self.answers)} if short else {},
        }

    def option_fields(self):
        correct = set(map(int, self.answers)) if self.options else set()
        if not correct.issubset(range(1, len(self.options) + 1)) or len(correct) != (
            len(self.answers) if self.options else 0
        ):
            raise ValidationError("Invalid or duplicate correct option positions.")
        return [
            {"position": position, "content": label, "is_correct": position in correct}
            for position, label in enumerate(self.options, 1)
        ]


@dataclass(frozen=True)
class Form:
    subject_key: str
    subject: str
    skill: str
    level: str
    items: tuple[Item, ...]

    @property
    def difficulty(self):
        return self.level.partition("-")[0]

    @property
    def slug(self):
        return f"{PREFIX}{self.subject_key}-{self.level}"

    @property
    def group(self):
        return (
            "python-beginner"
            if self.subject_key == "python" and self.difficulty == "beginner"
            else ""
        )

    @property
    def title(self):
        suffix = (" · Form B" if self.level.endswith("-b") else " · Form A") if self.group else ""
        return f"{self.subject} · {self.difficulty.title()}{suffix}"


def read_bank(text=None):
    data = {}
    subject = None
    content = BANK_FILE.read_text(encoding="utf-8") if text is None else text
    for number, line in enumerate(content.splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        try:
            if line.startswith("@"):
                subject = tuple(line[1:].split("|"))
                if len(subject) != 3 or not all(subject):
                    raise ValueError("Invalid subject heading.")
                continue
            level, key, topic, kind, objective, prompt, options, answers, explanation = line.split(
                "|"
            )
            if subject is None:
                raise ValueError("A question needs a subject heading.")
            item = Item(
                key,
                topic,
                kind,
                objective,
                prompt,
                tuple(options.split("~")) if options else (),
                tuple(answers.replace(",", "~").split("~"))
                if options
                else tuple(answers.split("~")),
                explanation,
            )
            data.setdefault((*subject, level), []).append(item)
        except ValueError as error:
            raise ValidationError(f"Bank line {number}: {error}") from error
    return [Form(*key, tuple(items)) for key, items in data.items()]


def validate_source(forms):
    from django.utils.text import slugify

    errors, identities, prompts, form_ids = [], set(), set(), set()
    coverage = {(form.subject_key, form.difficulty) for form in forms}
    expected = {(subject, level) for subject in SUBJECT_KEYS for level in Difficulty.values}
    for subject, difficulty in sorted(expected - coverage):
        errors.append(f"{subject}: missing {difficulty} coverage.")
    for subject, difficulty in sorted(coverage - expected):
        errors.append(f"{subject}: unexpected subject or difficulty {difficulty}.")
    for form in forms:
        if (
            form.slug in form_ids
            or slugify(form.slug) != form.slug
            or form.difficulty not in Difficulty.values
        ):
            errors.append(f"{form.slug}: repeated/invalid assessment identity or difficulty.")
        if len(form.items) != 2:
            errors.append(f"{form.slug}: this release requires two questions per form.")
        form_ids.add(form.slug)
        for item in form.items:
            identity = f"{form.slug}-{item.key}"
            fingerprint = normalize_text(item.prompt, False)
            fields = item.fields(form.difficulty)
            if (
                identity in identities
                or slugify(identity) != identity
                or len(identity) > 100
                or not all(
                    value.strip()
                    for value in (item.prompt, item.topic, item.objective, item.explanation)
                )
                or item.kind not in QuestionVersion.Kind.values
                or len(item.topic) > 80
                or len(item.objective) > 220
            ):
                errors.append(
                    f"{identity}: invalid or duplicate question identity or required field."
                )
            if fingerprint in prompts:
                errors.append(f"{identity}: duplicate question content.")
            identities.add(identity)
            prompts.add(fingerprint)
            try:
                options = item.option_fields()
                # The same compiler validates database-backed question versions. Here the
                # option positions act as prospective option IDs before any writes.
                question = QuestionVersion(**fields)
                compile_question(
                    question,
                    options=[QuestionOption(pk=entry["position"], **entry) for entry in options],
                )
            except (ValidationError, ValueError) as error:
                errors.append(f"{identity}: {error}")
    return errors


@transaction.atomic
def seed_expansion(forms):
    errors = validate_source(forms)
    if errors:
        raise ValidationError(errors)
    for name, (category, description) in NEW_SKILLS.items():
        normalized = normalize_name(name)
        if not Skill.objects.filter(
            source=Skill.Source.SYSTEM, normalized_name=normalized
        ).exists():
            Skill.objects.get_or_create(
                source=Skill.Source.SYSTEM,
                normalized_name=normalized,
                defaults={
                    "name": name,
                    "category": SkillCategory.objects.get(slug=category),
                    "description": description,
                },
            )
    created = 0
    for form in forms:
        skill = Skill.objects.filter(
            source=Skill.Source.SYSTEM, normalized_name=normalize_name(form.skill)
        ).first()
        if skill is None:
            raise ValidationError(
                f"Missing system skill {form.skill!r}. Run seed_skill_catalogue first."
            )
        assessment, _ = Assessment.objects.get_or_create(slug=form.slug, defaults={"skill": skill})
        assessment = Assessment.objects.select_for_update().get(pk=assessment.pk)
        if assessment.skill_id != skill.pk:
            raise ValidationError(f"{form.slug} is already mapped to another skill.")
        if assessment.versions.exists():
            continue
        version = AssessmentVersion.objects.create(
            assessment=assessment,
            version=1,
            title=form.title,
            subject=form.subject,
            form_group=form.group,
            description=f"A short {form.difficulty} check covering "
            + ", ".join(dict.fromkeys(item.topic for item in form.items))
            + ".",
            difficulty=form.difficulty,
            duration_minutes={"beginner": 5, "intermediate": 7, "advanced": 9}[form.difficulty],
        )
        for position, item in enumerate(form.items, 1):
            identity = Question.objects.create(slug=f"{form.slug}-{item.key}")
            question = QuestionVersion.objects.create(
                question=identity, version=1, **item.fields(form.difficulty)
            )
            QuestionOption.objects.bulk_create(
                [QuestionOption(question_version=question, **data) for data in item.option_fields()]
            )
            AssessmentItem.objects.create(
                assessment_version=version, question_version=question, position=position
            )
        publish(version.pk)
        created += 1
    return created


def audit_published():
    errors, identities, versions, coverage = [], {}, set(), {}
    subjects_by_skill = {form.skill: form.subject for form in read_bank()}
    published = (
        AssessmentVersion.objects.exclude(status=AssessmentVersion.Status.DRAFT)
        .select_related("assessment__skill")
        .prefetch_related("items__question_version__options", "items__question_version__question")
    )
    for form in published:
        versions.add(form.pk)
        skill = form.assessment.skill
        signature = f"{form.assessment.slug} v{form.version}"
        if skill.source != Skill.Source.SYSTEM or form.difficulty not in Difficulty.values:
            errors.append(f"{signature}: invalid scope or difficulty.")
        items = list(form.items.all())
        frozen = form.snapshot.get("questions", [])
        subject = form.subject or subjects_by_skill.get(skill.name, skill.name)
        if form.status == AssessmentVersion.Status.PUBLISHED:
            counts = coverage.setdefault(subject, dict.fromkeys(Difficulty.values, 0))
            if form.difficulty in counts:
                counts[form.difficulty] += len(frozen)
        if not 1 <= len(items) <= 40 or [item.question_version_id for item in items] != [
            row["id"] for row in frozen
        ]:
            errors.append(f"{signature}: missing or mismatched snapshot membership.")
        for item, snapshot in zip(items, frozen, strict=False):
            question = item.question_version
            try:
                compiled = compile_question(question)
                if any(compiled.get(key) != value for key, value in snapshot.items()):
                    errors.append(f"{signature}: snapshot differs from question {question.pk}.")
            except ValidationError as error:
                errors.append(f"{signature}: question {question.pk}: {error}.")
            if (
                not question.is_locked
                or not 1 <= question.marks <= 100
                or question.difficulty not in Difficulty.values
            ):
                errors.append(
                    f"{signature}: invalid locked state, marks or difficulty for {question.pk}."
                )
            if form.subject and (
                not question.topic
                or not question.learning_objective
                or question.difficulty != form.difficulty
            ):
                errors.append(f"{signature}: missing learning metadata or mismatched difficulty.")
            fingerprint = normalize_text(question.content, False)
            previous = identities.setdefault(fingerprint, question.question_id)
            if previous != question.question_id:
                errors.append(
                    f"{signature}: duplicate content under a different question identity."
                )
    return {
        "assessment_versions": len(versions),
        "unique_prompts": len(identities),
        "coverage": coverage,
        "errors": sorted(set(errors)),
    }
