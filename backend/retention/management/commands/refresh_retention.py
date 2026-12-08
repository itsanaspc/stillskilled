from uuid import UUID

from django.core.management.base import BaseCommand, CommandError

from retention.engine import BATCH_SIZE, refresh
from retention.selectors import active_tracks


class Command(BaseCommand):
    help = "Capture one retention snapshot per active tracked skill per UTC date."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run", action="store_true", help="Count eligible snapshots without writing."
        )
        parser.add_argument("--user", type=UUID, help="Only process this account UUID.")
        parser.add_argument("--skill", type=int, help="Only process this catalogue skill ID.")
        parser.add_argument("--batch-size", type=int, default=BATCH_SIZE)

    def handle(self, *args, **options):
        size = options["batch_size"]
        if not 1 <= size <= 500:
            raise CommandError("Batch size must be between 1 and 500.")
        if options["skill"] is not None and options["skill"] < 1:
            raise CommandError("Skill ID must be positive.")
        tracks = active_tracks()
        if options["user"]:
            tracks = tracks.filter(user_id=options["user"])
        if options["skill"]:
            tracks = tracks.filter(skill_id=options["skill"])
        dry_run = options["dry_run"]
        written, existing = refresh(tracks, dry_run=dry_run, batch_size=size)
        label = "Would create" if dry_run else "Created"
        self.stdout.write(
            f"{label} {written} retention snapshots; {existing} already exist for this UTC date."
        )
