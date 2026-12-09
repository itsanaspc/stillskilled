from django.contrib import admin

from .adaptive_models import AdaptiveAssignment, AdaptiveAttempt, AdaptiveBankItem
from .adaptive_policy import policy_for, sufficient
from .adaptive_sessions import published_pools


class ReadOnlyAdaptiveAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AdaptiveAttempt)
class AdaptiveAttemptAdmin(ReadOnlyAdaptiveAdmin):
    list_display = ("id", "skill_name", "status", "policy_version", "started_at", "finished_at")
    list_filter = ("status", "skill_name")
    fields = (
        "id",
        "skill_name",
        "status",
        "started_at",
        "expires_at",
        "finished_at",
        "policy",
        "pool_size",
        "context",
        "result",
    )
    readonly_fields = fields

    @admin.display(description="Policy")
    def policy_version(self, obj):
        return obj.policy["version"]

    @admin.display(description="Frozen pool size")
    def pool_size(self, obj):
        return len(obj.pool)


@admin.register(AdaptiveAssignment)
class AdaptiveAssignmentAdmin(ReadOnlyAdaptiveAdmin):
    list_display = ("attempt_id", "position", "identity", "answered_at", "awarded_marks")
    search_fields = ("=attempt_id", "identity")
    fields = ("attempt_id", "position", "identity", "audit", "answered_at", "awarded_marks")
    readonly_fields = fields


@admin.register(AdaptiveBankItem)
class AdaptiveBankAdmin(ReadOnlyAdaptiveAdmin):
    change_list_template = "admin/assessments/adaptivebankitem/change_list.html"
    list_display = ("subject", "skill", "question_version", "published", "review_status")
    list_filter = ("subject", "published", "review_status")
    list_select_related = ("skill", "question_version__question")
    fields = ("subject", "skill", "question_version", "published", "review_status")
    readonly_fields = fields

    def changelist_view(self, request, extra_context=None):
        if not self.has_view_permission(request):
            return super().changelist_view(request, extra_context)
        scopes = list(
            self.get_queryset(request)
            .order_by("subject")
            .values_list(
                "subject",
                "skill_id",
            )
            .distinct()
        )
        pools = published_pools([skill_id for _, skill_id in scopes])
        coverage = []
        for subject, skill_id in scopes:
            pool = pools.get(skill_id, [])
            policy = policy_for(pool)
            coverage.append(
                {
                    "subject": subject,
                    "count": len(pool),
                    "topics": policy["required_topics"],
                    "available": sufficient(pool, policy),
                }
            )
        return super().changelist_view(
            request,
            {
                **(extra_context or {}),
                "adaptive_coverage": coverage,
                "adaptive_policy": policy_for([]),
            },
        )
