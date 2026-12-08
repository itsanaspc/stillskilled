from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import ResearchConsentEvent, ResearchPrivacyMarker

POLICY_VERSION = "research-v1"


def current_event(user):
    return ResearchConsentEvent.objects.filter(user=user).first()


def consent_data(event):
    return {
        "participating": bool(
            event and event.participating and event.policy_version == POLICY_VERSION
        ),
        "policy_version": POLICY_VERSION,
        "recorded_policy_version": event.policy_version if event else None,
        "recorded_at": event.recorded_at if event else None,
    }


def invalidate_exports():
    now = timezone.now()
    ResearchPrivacyMarker.objects.filter(
        Q(invalidated_at__lt=now) | Q(invalidated_at__isnull=True), pk=1
    ).update(invalidated_at=now)


@transaction.atomic
def record_consent(user, participating):
    get_user_model().objects.select_for_update().only("pk").get(pk=user.pk)
    event = current_event(user)
    if event is None and not participating:
        return None
    if event and event.participating == participating and event.policy_version == POLICY_VERSION:
        return event
    event = ResearchConsentEvent.objects.create(
        user=user, participating=participating, policy_version=POLICY_VERSION
    )
    if not participating:
        invalidate_exports()
    return event
