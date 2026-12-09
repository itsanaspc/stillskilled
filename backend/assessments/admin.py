from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.urls import path, reverse
from django.utils.html import format_html

from skills.admin import AuditAdmin
from skills.models import Skill

from . import adaptive_admin  # noqa: F401
from .exposure import attempt_exposure
from .grading import compile_question
from .models import (
    Assessment,
    AssessmentAttempt,
    AssessmentItem,
    AssessmentResponse,
    AssessmentResult,
    AssessmentSchedule,
    AssessmentVersion,
    Question,
    QuestionOption,
    QuestionVersion,
)
from .publishing import preview_version, publish, retire


@admin.register(Assessment)
class AssessmentAdmin(admin.ModelAdmin):
    list_display = ("slug", "skill")
    search_fields = ("slug", "skill__name")
    list_select_related = ("skill",)

    def get_readonly_fields(self, request, obj=None):
        return ("slug", "skill") if obj else ()

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "skill":
            kwargs["queryset"] = Skill.objects.filter(source=Skill.Source.SYSTEM)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def has_delete_permission(self, request, obj=None):
        return False


class AssessmentItemInline(admin.TabularInline):
    model = AssessmentItem
    extra = 0

    def get_readonly_fields(self, request, obj=None):
        return (
            ("question_version", "position")
            if obj and obj.status != AssessmentVersion.Status.DRAFT
            else ()
        )

    def has_add_permission(self, request, obj=None):
        return obj is None or obj.status == AssessmentVersion.Status.DRAFT

    def has_delete_permission(self, request, obj=None):
        return obj is None or obj.status == AssessmentVersion.Status.DRAFT


@admin.register(AssessmentVersion)
class AssessmentVersionAdmin(admin.ModelAdmin):
    list_display = ("title", "version", "status", "difficulty", "preview_link")
    list_filter = ("status", "difficulty", "subject")
    search_fields = ("title", "assessment__slug")
    readonly_fields = ("status", "published_at")
    inlines = (AssessmentItemInline,)
    actions = ("publish_selected", "retire_selected")

    def has_change_permission(self, request, obj=None):
        return super().has_change_permission(request, obj) and (
            obj is None or obj.status == AssessmentVersion.Status.DRAFT
        )

    def has_delete_permission(self, request, obj=None):
        return False

    def get_urls(self):
        return [
            path(
                "<int:version_id>/preview/",
                self.admin_site.admin_view(self.preview),
                name="assessments_assessmentversion_preview",
            )
        ] + super().get_urls()

    @admin.display(description="Preview")
    def preview_link(self, obj):
        return format_html(
            '<a href="{}">Preview questions</a>',
            reverse("admin:assessments_assessmentversion_preview", args=[obj.pk]),
        )

    def preview(self, request, version_id):
        version = get_object_or_404(AssessmentVersion, pk=version_id)
        if not self.has_view_permission(request, version):
            return JsonResponse({"detail": "Preview unavailable."}, status=403)
        try:
            return JsonResponse({"title": version.title, "questions": preview_version(version)})
        except ValidationError as error:
            return JsonResponse({"detail": error.messages}, status=400)

    def transition(self, request, queryset, operation):
        for version in queryset.order_by("assessment_id", "version"):
            try:
                operation(version.pk)
            except ValidationError as error:
                self.message_user(
                    request, f"{version}: {' '.join(error.messages)}", level=messages.ERROR
                )
            else:
                self.message_user(request, f"Updated publication status for {version}.")

    @admin.action(description="Publish selected drafts")
    def publish_selected(self, request, queryset):
        self.transition(request, queryset, publish)

    @admin.action(description="Retire selected versions")
    def retire_selected(self, request, queryset):
        self.transition(request, queryset, retire)


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    search_fields = ("slug",)

    def get_readonly_fields(self, request, obj=None):
        return ("slug",) if obj else ()

    def has_delete_permission(self, request, obj=None):
        return False


class QuestionOptionInline(admin.TabularInline):
    model = QuestionOption
    extra = 0

    def has_add_permission(self, request, obj=None):
        return obj is None or not obj.is_locked

    def has_delete_permission(self, request, obj=None):
        return obj is None or not obj.is_locked


@admin.register(QuestionVersion)
class QuestionVersionAdmin(admin.ModelAdmin):
    list_display = ("question", "version", "topic", "kind", "difficulty", "is_locked")
    search_fields = ("question__slug", "content", "topic")
    list_filter = ("kind", "difficulty", "topic", "is_locked")
    readonly_fields = ("is_locked", "validation_status")
    inlines = (QuestionOptionInline,)

    @admin.display(description="Structural validation")
    def validation_status(self, obj):
        if obj is None or obj.pk is None:
            return "Save the draft to check its grading structure."
        try:
            compile_question(obj)
        except ValidationError as error:
            return " ".join(error.messages)
        return "Grading structure passed. Expert and empirical review are separate."

    def has_change_permission(self, request, obj=None):
        return super().has_change_permission(request, obj) and (obj is None or not obj.is_locked)

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AssessmentAttempt)
class AttemptAdmin(AuditAdmin):
    list_display = ("id", "user", "assessment_version", "status", "started_at", "expires_at")
    search_fields = ("user__email", "assessment_version__title")
    list_filter = ("status",)

    def get_readonly_fields(self, request, obj=None):
        fields = tuple(field.name for field in self.model._meta.concrete_fields)
        return (*fields, "exposure")

    @admin.display(description="Assigned question exposure")
    def exposure(self, obj):
        data = attempt_exposure(obj)
        return f"{data['assigned_count']} assigned, {data['repeated_count']} seen in an earlier assigned form."


@admin.register(AssessmentResult)
class ResultAdmin(AuditAdmin):
    list_display = ("attempt", "percentage", "passed", "grading_version", "completed_at")
    search_fields = ("attempt__user__email", "attempt__assessment_version__title")
    list_filter = ("passed", "grading_version")


admin.site.register(AssessmentResponse, AuditAdmin)
admin.site.register(AssessmentSchedule, AuditAdmin)
