from django.contrib import admin
from django.http import JsonResponse
from django.urls import path
from django.utils import timezone

from skills.admin import AuditAdmin

from .exports import readiness
from .models import ResearchConsentEvent


@admin.register(ResearchConsentEvent)
class ResearchConsentAdmin(AuditAdmin):
    change_list_template = "admin/research/researchconsentevent/change_list.html"
    list_display = ("id", "participant_reference", "participating", "policy_version", "recorded_at")
    list_filter = ("participating", "policy_version")
    fields = ("participant_reference", "participating", "policy_version", "recorded_at")
    readonly_fields = fields

    @admin.display(description="Participant account reference")
    def participant_reference(self, obj):
        return str(obj.user_id)

    def get_urls(self):
        return [
            path(
                "readiness/",
                self.admin_site.admin_view(self.readiness_report),
                name="research_readiness",
            ),
        ] + super().get_urls()

    def readiness_report(self, request):
        if not self.has_view_permission(request):
            return JsonResponse({"detail": "Permission denied."}, status=403)
        return JsonResponse(readiness(timezone.now()), json_dumps_params={"indent": 2})
