from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response

from core.api import PrivateResponseView
from core.records import Conflict, WorkspacePagination
from skills.selectors import owned_skills

from .exposure import attempt_exposure
from .grading import public_question
from .models import AssessmentAttempt
from .selectors import published_versions, results_for, schedules_for, statistics
from .serializers import (
    AttemptFilter,
    CatalogueFilter,
    ResponsesInput,
    ScheduleInput,
    StartInput,
    assessment_data,
    attempt_data,
    result_summary,
    schedule_data,
)
from .workflows import attempts_for, configure_schedule, limit, save_responses, start, submit


def validated(serializer, data):
    instance = serializer(data=data)
    instance.is_valid(raise_exception=True)
    return instance.validated_data


class AssessmentAPIView(PrivateResponseView):
    def page(self, queryset, render):
        pager = WorkspacePagination()
        page = pager.paginate_queryset(queryset, self.request, view=self)
        return pager.get_paginated_response([render(item) for item in page])


def catalogue_item(version):
    return {**assessment_data(version), "user_skill": version.user_skill_id}


def attempt_view(attempt):
    data = attempt_data(attempt)
    if data["status"] == AssessmentAttempt.Status.IN_PROGRESS:
        data["questions"] = [
            public_question(question)
            for question in attempt.assessment_version.snapshot["questions"]
        ]
        data["responses"] = [
            {"question_id": question_id, "answer": answer}
            for question_id, answer in attempt.responses.values_list(
                "question_version_id", "answer"
            )
        ]
    return data


class Catalogue(AssessmentAPIView):
    def get(self, request):
        selection = validated(CatalogueFilter, request.query_params)
        versions = published_versions(request.user)
        if "skill" in selection:
            versions = versions.filter(assessment__skill_id=selection["skill"])
        if "difficulty" in selection:
            versions = versions.filter(difficulty=selection["difficulty"])
        if "subject" in selection:
            versions = versions.filter(subject=selection["subject"])
        if "topic" in selection:
            versions = versions.filter(items__question_version__topic=selection["topic"]).distinct()
        return self.page(versions, catalogue_item)


class AssessmentDetail(AssessmentAPIView):
    def get(self, request, assessment_id):
        return Response(
            catalogue_item(
                get_object_or_404(published_versions(request.user), assessment_id=assessment_id)
            )
        )


class StartAttempt(AssessmentAPIView):
    def post(self, request, assessment_id):
        limit(request.user, "assessment_start")
        version = get_object_or_404(published_versions(request.user), assessment_id=assessment_id)
        track = validated(StartInput, request.data)["user_skill"]
        attempt, created = start(request.user, version, track)
        return Response(
            attempt_view(attempt), status=status.HTTP_201_CREATED if created else status.HTTP_200_OK
        )


class AttemptList(AssessmentAPIView):
    def get(self, request):
        selection = validated(AttemptFilter, request.query_params)
        items = attempts_for(request.user).select_related("assessment_version__assessment")
        now = timezone.now()
        if "user_skill" in selection:
            track = get_object_or_404(owned_skills(request.user), pk=selection["user_skill"])
            items = items.filter(user_skill=track)
        if selection.get("status") == AssessmentAttempt.Status.EXPIRED:
            items = items.filter(Q(status="expired") | Q(status="in_progress", expires_at__lte=now))
        elif selection.get("status") == AssessmentAttempt.Status.IN_PROGRESS:
            items = items.filter(status="in_progress", expires_at__gt=now)
        elif selection.get("status") == AssessmentAttempt.Status.COMPLETED:
            items = items.filter(status="completed")
        return self.page(items, lambda item: attempt_data(item, now=now))


class AttemptDetail(AssessmentAPIView):
    def get(self, request, attempt_id):
        attempt = get_object_or_404(
            attempts_for(request.user).select_related("assessment_version__assessment"),
            pk=attempt_id,
        )
        return Response(attempt_view(attempt))


class Responses(AssessmentAPIView):
    def patch(self, request, attempt_id):
        limit(request.user, "assessment_responses")
        answers = validated(ResponsesInput, request.data)["responses"]
        return Response(attempt_view(save_responses(request.user, attempt_id, answers)))


class Exposure(AssessmentAPIView):
    def get(self, request, attempt_id):
        attempt = get_object_or_404(
            attempts_for(request.user).select_related("assessment_version"), pk=attempt_id
        )
        return Response(attempt_exposure(attempt))


class Submit(AssessmentAPIView):
    def post(self, request, attempt_id):
        attempt = get_object_or_404(attempts_for(request.user), pk=attempt_id)
        if attempt.status != AssessmentAttempt.Status.COMPLETED:
            limit(request.user, "assessment_submit")
        answers = validated(ResponsesInput, request.data)["responses"]
        return Response(result_summary(submit(request.user, attempt_id, answers)))


class Result(AssessmentAPIView):
    def get(self, request, attempt_id):
        attempt = get_object_or_404(attempts_for(request.user), pk=attempt_id)
        if attempt.status != AssessmentAttempt.Status.COMPLETED:
            raise Conflict("Results are available after submission.")
        result = get_object_or_404(results_for(request.user), attempt=attempt)
        snapshot = result.attempt.assessment_version.snapshot["questions"]
        responses = {row.question_version_id: row for row in result.attempt.responses.all()}
        feedback = []
        for question in snapshot:
            row = responses[question["id"]]
            feedback.append(
                {
                    **public_question(question),
                    "answer": row.answer,
                    "awarded_marks": row.awarded_marks,
                    "feedback": row.feedback,
                    "explanation": question["explanation"],
                    "practice_topic": question["practice_topic"],
                }
            )
        return Response({**result_summary(result), "feedback": feedback})


class History(AssessmentAPIView):
    def get(self, request, track_id):
        track = get_object_or_404(owned_skills(request.user), pk=track_id)
        return self.page(
            results_for(request.user).filter(attempt__user_skill=track), result_summary
        )


class ScheduleList(AssessmentAPIView):
    def get(self, request):
        return self.page(schedules_for(request.user), schedule_data)


class ScheduleDetail(AssessmentAPIView):
    def get(self, request, track_id):
        track = get_object_or_404(owned_skills(request.user).filter(is_archived=False), pk=track_id)
        entry = schedules_for(request.user).filter(user_skill=track).first()
        return Response({"schedule": schedule_data(entry) if entry else None})

    def patch(self, request, track_id):
        inputs = validated(ScheduleInput, request.data)
        return Response(schedule_data(configure_schedule(request.user, track_id, **inputs)))


class Statistics(AssessmentAPIView):
    def get(self, request):
        selection = validated(AttemptFilter, request.query_params)
        return Response(statistics(request.user, selection.get("user_skill")))
