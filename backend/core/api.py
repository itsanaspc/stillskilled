from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.utils.cache import add_never_cache_headers
from django.views.csrf import csrf_failure as django_csrf_failure
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView, exception_handler


def api_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is not None and getattr(exc, "default_code", None) == "not_authenticated":
        response.data = {"code": "not_authenticated", "detail": "Sign in to continue."}
    if response is not None and response.status_code == 404:
        response.data = {"code": "not_found", "detail": "The requested record was not found."}
    if response is not None and response.status_code == 404:
        response.data = {"code": "not_found", "detail": "The requested record was not found."}
    return response


def csrf_failure(request, reason=""):
    if not request.path.startswith("/api/"):
        return django_csrf_failure(request, reason=reason)
    response = JsonResponse(
        {"code": "csrf_failed", "detail": "Request verification failed."}, status=403
    )
    add_never_cache_headers(response)
    return response


class PrivateResponseMixin:
    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        add_never_cache_headers(response)
        return response


class PrivateResponseView(PrivateResponseMixin, APIView):
    pass


class CsrfView(PrivateResponseView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"csrf_token": get_token(request)})


class LivenessView(PrivateResponseView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"status": "ok"})
