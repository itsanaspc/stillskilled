from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.response import Response

from core.api import PrivateResponseMixin, PrivateResponseView
from core.records import WorkspacePagination, create_for_active_skill
from skills.selectors import owned_skills

from .selectors import dashboard, filtered_logs, owned_logs, practice_activity, practice_stats
from .serializers import LogPracticeSerializer, PracticeSerializer


class PracticeList(PrivateResponseMixin, generics.ListAPIView):
    serializer_class = PracticeSerializer
    pagination_class = WorkspacePagination

    def get_queryset(self):
        return filtered_logs(self.request.user, self.request.query_params).select_related(
            "user_skill__skill"
        )

    def post(self, request):
        serializer = LogPracticeSerializer(data=request.data, context=self.get_serializer_context())
        serializer.is_valid(raise_exception=True)
        track = serializer.validated_data["user_skill"]
        log = create_for_active_skill(owned_skills(request.user), track.pk, serializer.save)
        return Response(self.get_serializer(log).data, status=status.HTTP_201_CREATED)


class PracticeDetail(PrivateResponseMixin, generics.RetrieveDestroyAPIView):
    serializer_class = PracticeSerializer

    def get_queryset(self):
        return owned_logs(self.request.user).select_related("user_skill__skill")

    @transaction.atomic
    def patch(self, request, pk):
        log = get_object_or_404(self.get_queryset().select_for_update(of=("self",)), pk=pk)
        serializer = self.get_serializer(log, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        if serializer.validated_data:
            serializer.save()
        return Response(serializer.data)


class PracticeStats(PrivateResponseView):
    def get(self, request):
        logs = filtered_logs(request.user, request.query_params)
        today = timezone.localdate()
        return Response(
            {
                "practice": practice_stats(logs, today),
                "practice_activity": practice_activity(logs, today),
            }
        )


class Dashboard(PrivateResponseView):
    def get(self, request):
        return Response(dashboard(request.user))
