from django.core.management.base import BaseCommand
from django.utils import timezone

from core.models import AuthAttemptWindow


class Command(BaseCommand):
    help = "Delete expired authentication rate-limit counters."

    def handle(self, *args, **options):
        count, _ = AuthAttemptWindow.objects.filter(expires_at__lt=timezone.now()).delete()
        self.stdout.write(f"Removed {count} expired counters.")
