from django.contrib import admin

from .configuration import configuration
from .models import Conversation, Counter


class MetadataAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Counter)
class CounterAdmin(MetadataAdmin):
    list_display = ("key", "count", "blocked_until")
    readonly_fields = list_display
    change_list_template = "admin/recalla/counter/change_list.html"

    def changelist_view(self, request, extra_context=None):
        config = configuration()
        return super().changelist_view(
            request,
            {
                **(extra_context or {}),
                "recalla_enabled": config.enabled,
                "recalla_providers": [item.name for item in config.providers()],
            },
        )


@admin.register(Conversation)
class ConversationAdmin(MetadataAdmin):
    list_display = ("id", "created_at", "updated_at")
    fields = list_display
    readonly_fields = list_display
