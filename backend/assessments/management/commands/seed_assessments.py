from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from skills.models import Skill, normalize_name

from ...catalogue import STARTER
from ...models import (
    Assessment,
    AssessmentItem,
    AssessmentVersion,
    Question,
    QuestionOption,
    QuestionVersion,
)
from ...publishing import publish


class Command(BaseCommand):
    help = "Seed and publish the original starter assessments."

    @transaction.atomic
    def handle(self, *args, **options):
        created = 0
        for slug, skill_name, title, difficulty, questions in STARTER:
            skill = Skill.objects.filter(
                source=Skill.Source.SYSTEM, normalized_name=normalize_name(skill_name)
            ).first()
            if skill is None:
                raise CommandError(
                    f"Missing catalogue skill {skill_name}. Run seed_skill_catalogue first."
                )
            assessment, _ = Assessment.objects.get_or_create(slug=slug, defaults={"skill": skill})
            if assessment.versions.exists():
                continue
            version = AssessmentVersion.objects.create(
                assessment=assessment,
                version=1,
                title=title,
                description=f"A focused check of {skill_name} reasoning and interpretation.",
                difficulty=difficulty,
                duration_minutes=8 if difficulty == "beginner" else 12,
                passing_percentage=70,
            )
            for position, (kind, prompt, choices, scores, explanation, topic, rubric) in enumerate(
                questions, 1
            ):
                key, _ = Question.objects.get_or_create(slug=f"{slug}-{position}")
                question = QuestionVersion.objects.create(
                    question=key,
                    version=1,
                    kind=kind,
                    content=prompt,
                    difficulty=difficulty,
                    marks=2 if kind == "multiple" else 1,
                    rubric=rubric,
                    explanation=explanation,
                    practice_topic=topic,
                )
                for ordinal, label in enumerate(choices, 1):
                    QuestionOption.objects.create(
                        question_version=question,
                        position=ordinal,
                        content=label,
                        is_correct=ordinal in scores,
                    )
                AssessmentItem.objects.create(
                    assessment_version=version, question_version=question, position=position
                )
            publish(version.pk)
            created += 1
        count = sum(len(entry[-1]) for entry in STARTER)
        self.stdout.write(
            f"Starter catalogue: {len(STARTER)} assessments and {count} questions. Created {created} assessment versions."
        )
