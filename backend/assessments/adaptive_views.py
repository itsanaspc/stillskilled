from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.response import Response

from core.records import Conflict, StrictFieldsMixin
from skills.selectors import owned_skills

from .adaptive_sessions import Status, availability, history_for, history_row, session, start
from .models import Difficulty
from .views import AssessmentAPIView, validated
from .workflows import limit


class StartInput(StrictFieldsMixin, serializers.Serializer):
    user_skill = serializers.IntegerField(min_value=1, max_value=2**63 - 1)
    request_id = serializers.UUIDField()
    difficulty = serializers.ChoiceField(choices=Difficulty.values, required=False)


class AnswerInput(StrictFieldsMixin, serializers.Serializer):
    assignment = serializers.UUIDField()
    answer = serializers.JSONField()


class HistoryFilter(serializers.Serializer):
    user_skill = serializers.IntegerField(min_value=1, max_value=2**63 - 1, required=False)


class Availability(AssessmentAPIView):
    def get(self, request):
        return Response({"skills": list(availability(request.user))})


class Attempts(AssessmentAPIView):
    def get(self, request):
        now = timezone.now()
        attempts = history_for(request.user).defer("pool", "context", "policy", "result")
        track_id = validated(HistoryFilter, request.query_params).get("user_skill")
        if track_id is not None:
            track = get_object_or_404(owned_skills(request.user), pk=track_id)
            attempts = attempts.filter(user_skill=track)
        return self.page(attempts, lambda attempt: history_row(attempt, now))

    def post(self, request):
        limit(request.user, "adaptive_start")
        fields = validated(StartInput, request.data)
        data, created = start(
            request.user,
            fields["user_skill"],
            fields["request_id"],
            fields.get("difficulty"),
        )
        if data is None:
            raise Conflict(
                {
                    "code": "adaptive_unavailable",
                    "detail": "This skill does not currently have enough published adaptive questions.",
                }
            )
        return Response(data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class Detail(AssessmentAPIView):
    def get(self, request, attempt_id):
        return Response(session(request.user, attempt_id))


class Answer(AssessmentAPIView):
    def post(self, request, attempt_id):
        limit(request.user, "adaptive_write")
        fields = validated(AnswerInput, request.data)
        return Response(session(request.user, attempt_id, **fields))


class Finish(AssessmentAPIView):
    def post(self, request, attempt_id):
        limit(request.user, "adaptive_write")
        return Response(session(request.user, attempt_id, end=True))


class Result(AssessmentAPIView):
    def get(self, request, attempt_id):
        data = session(request.user, attempt_id)
        if data["status"] == Status.ACTIVE:
            raise Conflict(
                {
                    "code": "adaptive_in_progress",
                    "detail": "The result will be available once this attempt ends.",
                }
            )
        return Response(data)
