import json

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from research.exports import check_export, export_dataset, export_destination, readiness


class Command(BaseCommand):
    help = "Export eligible research data under .research-exports with a versioned manifest."

    def add_arguments(self, parser):
        parser.add_argument("--output", help="New export directory under .research-exports.")
        parser.add_argument(
            "--dry-run", action="store_true", help="Show aggregate results without writing."
        )
        parser.add_argument("--skill", type=int, help="Limit to a system catalogue skill ID.")
        parser.add_argument(
            "--check", help="Validate an existing export against later withdrawals."
        )

    def handle(self, *args, **options):
        output, dry_run, check, skill = (
            options["output"],
            options["dry_run"],
            options["check"],
            options["skill"],
        )
        if skill is not None and skill < 1:
            raise CommandError("Skill ID must be positive.")
        try:
            if check:
                if output or dry_run or skill is not None:
                    raise ValueError("--check must be used on its own.")
                check_export(export_destination(check))
                self.stdout.write("Export integrity verified. No later withdrawal was found.")
                return
            now = timezone.now()
            if dry_run:
                result = readiness(now, skill)
            elif output:
                result = export_dataset(export_destination(output), now, skill)
            else:
                raise ValueError("Specify --output or use --dry-run.")
        except (ValueError, OSError, KeyError, TypeError) as error:
            raise CommandError(str(error)) from error
        self.stdout.write(json.dumps(result, sort_keys=True, indent=2))
