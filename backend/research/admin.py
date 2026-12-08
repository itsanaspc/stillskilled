from django.contrib import admin
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html

from skills.admin import AuditAdmin

from .experiments.cli import comparison
from .experiments.registry import (
    invalidate_stale,
    public_record,
    status_report,
    verified_lineage,
    verify_record,
)
from .exports import readiness
from .models import ModelExperiment, ResearchConsentEvent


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


@admin.register(ModelExperiment)
class ModelExperimentAdmin(AuditAdmin):
    change_list_template = "admin/research/modelexperiment/change_list.html"
    list_display = ("id", "algorithm", "protocol", "status", "created_at", "approved_at")
    list_filter = ("protocol", "status", "algorithm")
    search_fields = ("id", "model_version", "prepared_dataset_id")
    fields = (
        "id",
        "prepared_dataset_id",
        "protocol",
        "algorithm",
        "model_version",
        "status",
        "created_at",
        "approved_at",
        "review_note",
        "aggregate_report",
    )
    readonly_fields = fields

    @admin.display(description="Evaluation")
    def aggregate_report(self, obj):
        url = reverse("admin:research_experiment_report", args=[obj.pk])
        return format_html('<a href="{}">Verified aggregate report</a>', url)

    def get_urls(self):
        return [
            path(
                "status/",
                self.admin_site.admin_view(self.aggregate_status),
                name="research_experiment_status",
            ),
            path(
                "<uuid:identifier>/report/",
                self.admin_site.admin_view(self.report_view),
                name="research_experiment_report",
            ),
        ] + super().get_urls()

    def changelist_view(self, request, extra_context=None):
        invalidate_stale()
        return super().changelist_view(request, extra_context=extra_context)

    def aggregate_status(self, request):
        if not self.has_view_permission(request):
            return JsonResponse({"detail": "Permission denied."}, status=403)
        return JsonResponse(status_report())

    def report_view(self, request, identifier):
        if not self.has_view_permission(request):
            return JsonResponse({"detail": "Permission denied."}, status=403)
        invalidate_stale()
        row = get_object_or_404(ModelExperiment, pk=identifier)
        if row.status == ModelExperiment.Status.INVALIDATED:
            return JsonResponse({"experiment": public_record(row), "report": "unavailable"})
        try:
            manifest, _ = verify_record(row)
            verified_lineage(manifest)
        except (ValueError, OSError, KeyError, TypeError):
            return JsonResponse({"experiment": public_record(row), "report": "unavailable"})
        return JsonResponse({"experiment": public_record(row), **comparison(manifest)})
