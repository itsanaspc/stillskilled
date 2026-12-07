from django.contrib import admin

from skills.admin import AuditAdmin

from .models import PracticeLog


@admin.register(PracticeLog)
class PracticeLogAdmin(AuditAdmin):
    list_display = ("user_skill", "practised_at", "duration_minutes", "activity_type", "confidence")
    list_filter = ("activity_type", "practised_at")
    list_select_related = ("user_skill__skill", "user_skill__user")
    search_fields = ("user_skill__skill__name", "user_skill__user__email")
