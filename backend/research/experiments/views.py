from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.response import Response

from core.api import PrivateResponseView
from core.rate_limit import consume_attempt
from skills.selectors import owned_skills

from .prediction import prediction_for


class PredictionQuery(serializers.Serializer):
    attempt = serializers.IntegerField(required=False, min_value=1, max_value=2**63 - 1)


class AssessmentPrediction(PrivateResponseView):
    def get(self, request, skill_id):
        track = get_object_or_404(
            owned_skills(request.user).select_related("user", "skill"), pk=skill_id
        )
        query = PredictionQuery(data=request.query_params)
        query.is_valid(raise_exception=True)
        wait = consume_attempt("assessment_prediction", str(request.user.pk))
        if wait is not None:
            return Response(
                {"detail": "Too many prediction requests."},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
                headers={"Retry-After": str(wait)},
            )
        return Response(prediction_for(track, query.validated_data.get("attempt")))
