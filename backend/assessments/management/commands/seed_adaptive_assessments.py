import json

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from assessments.adaptive_bank import seed_and_audit


class Command(BaseCommand):
    help = "Publish or audit the structurally validated Phase 6.5 adaptive question bank."

    def add_arguments(self, parser):
        parser.add_argument("--check", action="store_true", help="Audit without writing.")

    def handle(self, *args, **options):
        try:
            report = seed_and_audit(check=options["check"])
        except (ValidationError, ValueError) as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(json.dumps(report, indent=2, sort_keys=True))
