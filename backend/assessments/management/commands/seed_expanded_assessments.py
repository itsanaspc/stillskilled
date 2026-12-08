from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from assessments.expanded_bank import read_bank, seed_expansion


class Command(BaseCommand):
    help = "Validate, seed and publish the original Phase 6.1 question bank."

    def handle(self, *args, **options):
        try:
            forms = read_bank()
            added = seed_expansion(forms)
        except ValidationError as error:
            raise CommandError("\n".join(error.messages)) from error
        self.stdout.write(
            f"Expansion: {len(forms)} forms, {sum(len(form.items) for form in forms)} questions. Created {added} versions."
        )
