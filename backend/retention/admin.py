from django.contrib import admin

from skills.admin import AuditAdmin

from .models import RetentionConfiguration, SkillRetentionSnapshot


@admin.register(RetentionConfiguration)
class RetentionConfigurationAdmin(admin.ModelAdmin):
    list_display = ("version", "algorithm", "half_life_days", "change_reason", "created_at")
    readonly_fields = ("algorithm", "created_at", "recommendation_rules")

    @admin.display(description="Recommendation priority")
    def recommendation_rules(self, obj):
        return (
            "Initial check when a baseline is missing and a published assessment exists. "
            "Existing due reassessment takes priority for assessed skills. "
            "Without a schedule, high risk or older evidence can prompt reassessment. "
            "Otherwise review elevated risk, plan stale practice, or maintain recent practice. "
            "Disabled scheduling remains disabled."
        )

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SkillRetentionSnapshot)
class SkillRetentionSnapshotAdmin(AuditAdmin):
    list_display = ("user_skill", "calculation_day", "configuration", "index", "risk", "quality")
    list_filter = ("risk", "quality", "configuration")
    list_select_related = ("user_skill__skill", "configuration")
    search_fields = ("user_skill__skill__name", "user_skill__user__email")
