from django.contrib import admin

from .engine import POLICY, WEIGHTS
from .models import ActivityTemplate, Prerequisite, Resource, Topic


class ContentAdmin(admin.ModelAdmin):
    list_display = ("title", "topic", "difficulty", "minutes", "active")
    list_filter = ("difficulty", "active", "topic__skill")
    search_fields = ("title", "topic__name", "topic__skill__name")
    list_select_related = ("topic", "topic__skill")


@admin.register(Resource)
class ResourceAdmin(ContentAdmin):
    list_display = (*ContentAdmin.list_display, "verification", "reviewed_on")
    list_filter = (*ContentAdmin.list_filter, "verification", "format")
    search_fields = (*ContentAdmin.search_fields, "provider", "url")


@admin.register(ActivityTemplate)
class ActivityTemplateAdmin(ContentAdmin):
    pass


@admin.register(Topic)
class TopicAdmin(admin.ModelAdmin):
    list_display = ("name", "skill", "slug")
    search_fields = ("name", "skill__name")


@admin.register(Prerequisite)
class PrerequisiteAdmin(admin.ModelAdmin):
    list_display = ("skill", "topic", "requires_skill", "requires_topic", "optional")
    list_filter = ("optional",)
    search_fields = ("skill__name", "requires_skill__name", "topic__name", "reason")
    list_select_related = ("skill", "topic", "requires_skill", "requires_topic")
    readonly_fields = ("ranking_policy",)

    @admin.display(description="Versioned ranking policy (read-only)")
    def ranking_policy(self, obj):
        return f"{POLICY} | " + ", ".join(f"{key}: {value}" for key, value in WEIGHTS.items())
