from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.text import slugify

from assessments.models import Difficulty
from learning.catalogue import CATALOGUE, SKILL_EDGES, TOPIC_EDGES
from learning.models import ActivityTemplate, Format, Prerequisite, Resource, Topic
from learning.resource_links import LINKS, REVIEWED_ON
from skills.models import Skill


def seed_row(model, slug, **fields):
    if model.objects.filter(slug=slug).exists():
        return 0
    row = model(slug=slug, **fields)
    row.full_clean()
    row.save()
    return 1


class Command(BaseCommand):
    help = "Seed reviewed resources, original learning activities, and curated prerequisites."

    @transaction.atomic
    def handle(self, *args, **options):
        skills = {
            skill.name: skill
            for skill in Skill.objects.filter(
                source=Skill.Source.SYSTEM,
                name__in=CATALOGUE,
            )
        }
        missing = sorted(CATALOGUE.keys() - skills.keys())
        if missing:
            raise CommandError(
                "Seed the expanded assessment catalogue first. Missing skills: "
                + ", ".join(missing)
            )
        resources = activities = 0
        for skill, rows in CATALOGUE.items():
            for index, (topic_name, title, instructions, completion) in enumerate(rows):
                topic = self.topic(skills[skill], topic_name)
                key = f"{slugify(skill)}-{topic.slug}"
                difficulty = tuple(Difficulty.values)[index]
                provider, link = LINKS[skill][index]
                objective = title + "."
                resources += seed_row(
                    Resource,
                    key,
                    topic=topic,
                    title=f"{provider}: {topic.name}",
                    objective=objective,
                    description=f"Read the relevant sections on {topic.name.lower()} before trying the related exercise.",
                    difficulty=difficulty,
                    minutes=(10, 12, 15)[index],
                    format=Format.READING,
                    provider=provider,
                    url=link,
                    reviewed_on=REVIEWED_ON,
                    verification=Resource.Verification.VERIFIED,
                )
                activities += seed_row(
                    ActivityTemplate,
                    key,
                    topic=topic,
                    title=title,
                    objective=objective,
                    difficulty=difficulty,
                    minutes=(10, 15, 20)[index],
                    instructions=instructions,
                    completion=completion,
                    resource=Resource.objects.get(slug=key),
                )
        for skill, required, optional, reason in SKILL_EDGES:
            Prerequisite.objects.get_or_create(
                skill=skills[skill],
                requires_skill=skills[required],
                topic=None,
                requires_topic=None,
                defaults={"optional": optional, "reason": reason},
            )
        for skill, current, required in TOPIC_EDGES:
            source = self.topic(skills[skill], current)
            target = self.topic(skills[skill], required)
            Prerequisite.objects.get_or_create(
                skill=skills[skill],
                requires_skill=skills[skill],
                topic=source,
                requires_topic=target,
                defaults={"reason": f"{required} is useful groundwork for {current.lower()}."},
            )
        self.stdout.write(
            self.style.SUCCESS(
                f"Added {resources} resources and {activities} activities across {len(skills)} subjects. "
                f"Catalogue totals: {Resource.objects.count()} resources, {ActivityTemplate.objects.count()} activities, "
                f"{Prerequisite.objects.count()} prerequisite relationships."
            )
        )

    def topic(self, skill, name):
        return Topic.objects.get_or_create(
            skill=skill, slug=slugify(name), defaults={"name": name}
        )[0]
