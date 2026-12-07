from django import forms
from django.contrib import admin

from .models import CompetencyEvidence, Skill, SkillCategory, UserSkill, normalize_name


@admin.register(SkillCategory)
class SkillCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "is_active", "updated_at")
    list_filter = ("is_active",)
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ("created_at", "updated_at")

    def has_delete_permission(self, request, obj=None):
        return False


class CatalogueSkillForm(forms.ModelForm):
    class Meta:
        model = Skill
        fields = ("name", "description", "category", "is_active")

    def clean_name(self):
        name = " ".join(self.cleaned_data["name"].split())
        normalized = normalize_name(name)
        if not 1 <= len(normalized) <= 300:
            raise forms.ValidationError("Enter a valid skill name.")
        if (
            Skill.objects.filter(source=Skill.Source.SYSTEM, normalized_name=normalized)
            .exclude(pk=self.instance.pk)
            .exists()
        ):
            raise forms.ValidationError("A system skill with this name already exists.")
        return name


@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    form = CatalogueSkillForm
    list_display = ("name", "category", "is_active", "updated_at")
    list_filter = ("category", "is_active")
    list_select_related = ("category",)
    search_fields = ("name", "normalized_name")
    readonly_fields = ("normalized_name", "created_at", "updated_at")

    def get_queryset(self, request):
        return super().get_queryset(request).filter(source=Skill.Source.SYSTEM)

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        if not change:
            obj.source = Skill.Source.SYSTEM
        super().save_model(request, obj, form, change)


class AuditAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(UserSkill)
class UserSkillAdmin(AuditAdmin):
    list_display = ("skill", "user", "proficiency", "priority", "is_archived", "added_at")
    list_filter = ("is_archived", "priority", "proficiency")
    list_select_related = ("skill", "user")
    search_fields = ("skill__name", "user__email")


@admin.register(CompetencyEvidence)
class EvidenceAdmin(AuditAdmin):
    list_display = ("user_skill", "source", "value", "measured_at")
    list_filter = ("source", "measured_at")
    list_select_related = ("user_skill__skill", "user_skill__user")
    search_fields = ("user_skill__skill__name", "user_skill__user__email")
