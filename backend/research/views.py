from rest_framework import serializers
from rest_framework.response import Response

from core.api import PrivateResponseView
from core.records import StrictFieldsMixin

from .consent import POLICY_VERSION, consent_data, current_event, record_consent


class ConsentInput(StrictFieldsMixin, serializers.Serializer):
    participating = serializers.BooleanField()
    policy_version = serializers.ChoiceField(choices=[POLICY_VERSION])

    def validate_participating(self, value):
        if type(self.initial_data.get("participating")) is not bool:
            raise serializers.ValidationError("Use a JSON boolean to confirm your choice.")
        return value


class ResearchConsent(PrivateResponseView):
    def get(self, request):
        return Response(consent_data(current_event(request.user)))

    def patch(self, request):
        form = ConsentInput(data=request.data)
        form.is_valid(raise_exception=True)
        event = record_consent(request.user, form.validated_data["participating"])
        return Response(consent_data(event))
