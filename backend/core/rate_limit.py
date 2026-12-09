import logging
from datetime import UTC, datetime
from math import ceil

from django.conf import settings
from django.db.models import F
from django.utils import timezone
from django.utils.crypto import salted_hmac

from .models import AuthAttemptWindow


def consume_attempt(scope, identifier, *, policy=None):
    """Return None if accepted, or the number of seconds until the next window."""
    limit, duration = policy if policy is not None else settings.AUTH_RATE_LIMITS[scope]
    timestamp = timezone.now().timestamp()
    window_end = (int(timestamp) // duration + 1) * duration
    key = salted_hmac(
        "skillexpiry.auth-window", f"{scope}:{window_end}:{identifier}", algorithm="sha256"
    ).hexdigest()
    AuthAttemptWindow.objects.get_or_create(
        key=key,
        defaults={"expires_at": datetime.fromtimestamp(window_end, UTC)},
    )
    accepted = AuthAttemptWindow.objects.filter(key=key, attempts__lt=limit).update(
        attempts=F("attempts") + 1,
    )
    if accepted:
        return None
    logging.getLogger("stillskilled.security").warning("rate_limit_reached scope=%s", scope)
    return max(1, ceil(window_end - timestamp))
