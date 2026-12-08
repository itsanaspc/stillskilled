import json

from django.core.management.base import BaseCommand, CommandError

from assessments.expanded_bank import audit_published, read_bank, validate_source


class Command(BaseCommand):
    help = "Run structural checks on the original bank source and published database snapshots."

    def handle(self, *args, **options):
        forms = read_bank()
        report = audit_published()
        report["source_errors"] = validate_source(forms)
        self.stdout.write(json.dumps(report, indent=2, sort_keys=True))
        if report["errors"] or report["source_errors"]:
            raise CommandError("Structural question bank validation has errors.")
