from django.core.exceptions import RequestDataTooBig
from django.http import JsonResponse

from .api import private_response


class ApiBodyLimit:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path_info.startswith("/api/") and request.method in (
            "POST",
            "PATCH",
            "PUT",
            "DELETE",
        ):
            try:
                # Apply Django's configured size limit before DRF opens its streaming parser.
                request.body
            except RequestDataTooBig:
                return private_response(
                    JsonResponse(
                        {
                            "code": "payload_too_large",
                            "detail": "The request body exceeds the application limit.",
                        },
                        status=413,
                    )
                )
        return self.get_response(request)
