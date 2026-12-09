from datetime import timedelta

from django.db import transaction
from django.db.models import F
from django.utils import timezone
from rest_framework.exceptions import Throttled

from core.rate_limit import consume_attempt

from .models import Counter, ProviderLease


def add_metric(key):
    Counter.objects.get_or_create(key=key)
    Counter.objects.filter(pk=key).update(count=F("count") + 1)


def metric(name, outcome):
    add_metric(f"{timezone.now().date().isoformat()}:{name}:{outcome}")


def limit_turn(user, config):
    for name, policy in (
        ("minute", (config.user_minute, 60)),
        ("day", (config.user_day, 86400)),
    ):
        delay = consume_attempt(f"recalla_{name}", str(user.pk), policy=policy)
        if delay is not None:
            raise Throttled(wait=delay)


def paused(provider, now=None):
    return Counter.objects.filter(
        pk=f"cooldown:{provider}", blocked_until__gt=now or timezone.now()
    ).exists()


@transaction.atomic
def lease_provider(provider, config, timeout):
    gate, _ = Counter.objects.get_or_create(key="provider-gate")
    Counter.objects.select_for_update().get(pk=gate.pk)
    now = timezone.now()
    if paused(provider, now):
        return None, "cooldown"
    ProviderLease.objects.filter(expires_at__lte=now).delete()
    if ProviderLease.objects.count() >= config.concurrent:
        return None, "busy"
    key = f"{now.date().isoformat()}:global:provider_calls"
    counter, _ = Counter.objects.get_or_create(key=key)
    if counter.count >= config.global_day:
        return None, "daily_limit"
    Counter.objects.filter(pk=key).update(count=F("count") + 1)
    return ProviderLease.objects.create(expires_at=now + timedelta(seconds=timeout + 15)), ""


def record_failure(provider, category):
    metric(provider, category)
    seconds = 600 if category in ("quota", "authentication") else 60
    until = timezone.now() + timedelta(seconds=seconds)
    Counter.objects.get_or_create(key=f"cooldown:{provider}")
    Counter.objects.filter(pk=f"cooldown:{provider}").update(blocked_until=until)
