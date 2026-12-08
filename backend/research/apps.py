from django.apps import AppConfig
from django.conf import settings
from django.db.models.signals import pre_delete


def invalidate_on_account_erasure(sender, instance, **kwargs):
    from .consent import invalidate_exports
    from .models import ResearchConsentEvent

    if ResearchConsentEvent.objects.filter(user_id=instance.pk, participating=True).exists():
        invalidate_exports()


class ResearchConfig(AppConfig):
    name = "research"

    def ready(self):
        pre_delete.connect(
            invalidate_on_account_erasure,
            sender=settings.AUTH_USER_MODEL,
            dispatch_uid="research_account_erasure",
        )
