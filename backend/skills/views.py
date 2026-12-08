from django.db import IntegrityError, transaction
from django.db.models import F, Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, serializers, status
from rest_framework.response import Response

from core.api import PrivateResponseMixin
from core.records import Conflict, WorkspacePagination, create_for_active_skill

from .models import CompetencyEvidence, Skill, SkillCategory, UserSkill, normalize_name
from .selectors import available_skills, owned_skills, portfolio
from .serializers import (
    CategorySerializer,
    CustomSkillSerializer,
    EvidenceSerializer,
    PortfolioEditSerializer,
    PortfolioSerializer,
    ReportEvidenceSerializer,
    SkillSerializer,
    TrackSkillSerializer,
)


class CatalogueFilters(serializers.Serializer):
    q = serializers.CharField(max_length=100, required=False, allow_blank=True)
    category = serializers.SlugField(max_length=80, required=False, allow_blank=True)


class SkillFilters(CatalogueFilters):
    source = serializers.ChoiceField(choices=Skill.Source.values, required=False)


class PortfolioFilters(CatalogueFilters):
    status = serializers.ChoiceField(choices=("active", "archived", "all"), default="active")
    sort = serializers.ChoiceField(choices=("name", "recent", "added"), default="name")


def filters(request, serializer):
    query = serializer(data=request.query_params)
    query.is_valid(raise_exception=True)
    return query.validated_data


class CategoryList(PrivateResponseMixin, generics.ListAPIView):
    queryset = SkillCategory.objects.filter(is_active=True)
    serializer_class = CategorySerializer
    pagination_class = WorkspacePagination


class SkillList(PrivateResponseMixin, generics.ListAPIView):
    serializer_class = SkillSerializer
    pagination_class = WorkspacePagination

    def get_queryset(self):
        selection = filters(self.request, SkillFilters)
        skills = available_skills(self.request.user)
        if value := selection.get("q"):
            skills = skills.filter(
                Q(normalized_name__contains=normalize_name(value)) | Q(description__icontains=value)
            )
        if value := selection.get("category"):
            skills = skills.filter(category__slug=value)
        if value := selection.get("source"):
            skills = skills.filter(source=value)
        return skills.select_related("category")


class CustomSkillCreate(PrivateResponseMixin, generics.GenericAPIView):
    serializer_class = CustomSkillSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        fields = serializer.validated_data
        try:
            with transaction.atomic():
                skill = Skill.objects.create(
                    owner=request.user, source=Skill.Source.PRIVATE, **fields
                )
                tracked = UserSkill.objects.create(user=request.user, skill=skill)
        except IntegrityError:
            if Skill.objects.filter(
                owner=request.user,
                source=Skill.Source.PRIVATE,
                normalized_name=normalize_name(fields["name"]),
            ).exists():
                raise Conflict("You already have a private skill with this name.") from None
            raise
        return Response(
            PortfolioSerializer(portfolio(request.user).get(pk=tracked.pk)).data,
            status=status.HTTP_201_CREATED,
        )


class CustomSkillDetail(PrivateResponseMixin, generics.GenericAPIView):
    serializer_class = CustomSkillSerializer

    def patch(self, request, pk):
        scope = Skill.objects.filter(owner=request.user, source=Skill.Source.PRIVATE)
        serializer = self.get_serializer(data=request.data, partial=True)
        try:
            with transaction.atomic():
                skill = get_object_or_404(scope.select_for_update(), pk=pk)
                serializer.is_valid(raise_exception=True)
                fields = serializer.validated_data
                if fields:
                    for field, value in fields.items():
                        setattr(skill, field, value)
                    skill.save(update_fields=(*fields, "updated_at"))
        except IntegrityError:
            name = serializer.validated_data.get("name")
            if name and scope.filter(normalized_name=normalize_name(name)).exclude(pk=pk).exists():
                raise Conflict("You already have a private skill with this name.") from None
            raise
        return Response(SkillSerializer(skill).data)


class PortfolioList(PrivateResponseMixin, generics.ListAPIView):
    serializer_class = PortfolioSerializer
    pagination_class = WorkspacePagination

    def get_queryset(self):
        selection = filters(self.request, PortfolioFilters)
        skills = portfolio(self.request.user)
        if selection["status"] != "all":
            skills = skills.filter(is_archived=selection["status"] == "archived")
        if value := selection.get("q"):
            skills = skills.filter(skill__normalized_name__contains=normalize_name(value))
        if value := selection.get("category"):
            skills = skills.filter(skill__category__slug=value)
        order = {
            "name": ("skill__normalized_name", "pk"),
            "added": ("-added_at", "pk"),
            "recent": (
                F("last_practised_at").desc(nulls_last=True),
                "skill__normalized_name",
                "pk",
            ),
        }
        return skills.order_by(*order[selection["sort"]])

    def post(self, request):
        serializer = TrackSkillSerializer(data=request.data, context=self.get_serializer_context())
        serializer.is_valid(raise_exception=True)
        fields = serializer.validated_data
        skill = fields["skill"]
        try:
            with transaction.atomic():
                tracked = UserSkill.objects.create(user=request.user, **fields)
        except IntegrityError:
            if owned_skills(request.user).filter(skill=skill).exists():
                raise Conflict(
                    "You already track this skill. Restore it if it is archived."
                ) from None
            raise
        return Response(
            self.get_serializer(portfolio(request.user).get(pk=tracked.pk)).data,
            status=status.HTTP_201_CREATED,
        )


class PortfolioDetail(PrivateResponseMixin, generics.RetrieveAPIView):
    serializer_class = PortfolioSerializer

    def get_queryset(self):
        return portfolio(self.request.user)

    def patch(self, request, pk):
        # Use the base queryset so writes never acquire aggregate row locks.
        tracked = get_object_or_404(owned_skills(request.user), pk=pk)
        serializer = PortfolioEditSerializer(tracked, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        fields = serializer.validated_data
        if fields:
            for field, value in fields.items():
                setattr(tracked, field, value)
            tracked.save(update_fields=(*fields, "updated_at"))
        return Response(self.get_serializer(self.get_object()).data)


class PortfolioStatus(PrivateResponseMixin, generics.GenericAPIView):
    serializer_class = PortfolioSerializer
    archived = False

    def post(self, request, pk):
        validator = EmptyBody(data=request.data)
        validator.is_valid(raise_exception=True)
        with transaction.atomic():
            tracked = get_object_or_404(
                owned_skills(request.user).select_for_update(of=("self",)), pk=pk
            )
            if tracked.is_archived != self.archived:
                tracked.is_archived = self.archived
                tracked.save(update_fields=("is_archived", "updated_at"))
        return Response(self.get_serializer(portfolio(request.user).get(pk=pk)).data)


class EmptyBody(serializers.Serializer):
    def to_internal_value(self, data):
        if data != {}:
            raise serializers.ValidationError({"detail": "This action takes no fields."})
        return super().to_internal_value(data)


class EvidenceList(PrivateResponseMixin, generics.ListAPIView):
    serializer_class = EvidenceSerializer
    pagination_class = WorkspacePagination

    def get_queryset(self):
        user_skill = get_object_or_404(owned_skills(self.request.user), pk=self.kwargs["pk"])
        return CompetencyEvidence.objects.filter(user_skill=user_skill).select_related(
            "assessment_result__attempt__assessment_version__assessment"
        )

    def post(self, request, pk):
        scope = owned_skills(request.user)
        get_object_or_404(scope, pk=pk)
        serializer = ReportEvidenceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        evidence = create_for_active_skill(scope, pk, serializer.save)
        return Response(self.get_serializer(evidence).data, status=status.HTTP_201_CREATED)
