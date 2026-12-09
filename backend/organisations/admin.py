from django.contrib import admin

from .models import (
    Assignment,
    AuditEvent,
    Invitation,
    JobRole,
    Membership,
    Organisation,
    Requirement,
    RequirementVersion,
    Team,
)


class InspectOnly(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Invitation)
class InvitationAdmin(InspectOnly):
    exclude = ("token_hash",)
    list_display = ("id", "organisation", "role", "expires_at", "accepted_at", "revoked_at")


@admin.register(AuditEvent)
class AuditEventAdmin(InspectOnly):
    list_display = ("organisation", "event", "actor", "created_at")
    ordering = ("-created_at",)


for model in (Organisation, Membership, Team, JobRole, Requirement, RequirementVersion, Assignment):
    admin.site.register(model, InspectOnly)
