from django.core.management.base import BaseCommand
from django.db import transaction

from skills.catalogue import STARTER_CATALOGUE
from skills.models import Skill, SkillCategory, normalize_name


class Command(BaseCommand):
    help = "Seed the starter system catalogue without changing existing records or user portfolios."

    @transaction.atomic
    def handle(self, *args, **options):
        category_count = 0
        skill_count = 0
        for slug, (name, description, entries) in STARTER_CATALOGUE.items():
            category, created = SkillCategory.objects.get_or_create(
                slug=slug,
                defaults={"name": name, "description": description},
            )
            category_count += created
            for name, description in entries.items():
                _, created = Skill.objects.get_or_create(
                    source=Skill.Source.SYSTEM,
                    normalized_name=normalize_name(name),
                    defaults={"name": name, "description": description, "category": category},
                )
                skill_count += created

        self.stdout.write(
            f"Starter catalogue: {len(STARTER_CATALOGUE)} categories, "
            f"{sum(len(entries) for _, _, entries in STARTER_CATALOGUE.values())} skills. "
            f"Created {category_count} categories and {skill_count} skills."
        )
