import json

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from research.exports import readiness


class Command(BaseCommand):
    help = "Report aggregate Phase 6.1 longitudinal data readiness without exporting rows."

    def add_arguments(self, parser):
        parser.add_argument("--skill", type=int, help="Limit to a system catalogue skill ID.")

    def handle(self, *args, **options):
        skill = options["skill"]
        if skill is not None and skill < 1:
            raise CommandError("Skill ID must be positive.")
        self.stdout.write(json.dumps(readiness(timezone.now(), skill), sort_keys=True, indent=2))
