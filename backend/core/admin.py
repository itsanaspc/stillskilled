from django.contrib.admin import AdminSite
from django.http import HttpResponse
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect

from .rate_limit import consume_attempt


class PlatformAdminSite(AdminSite):
    site_header = "StillSkilled administration"
    site_title = "StillSkilled admin"
    index_title = "StillSkilled site management"

    def has_permission(self, request):
        return super().has_permission(request) and request.user.is_superuser

    @method_decorator(csrf_protect)
    def login(self, request, extra_context=None):
        if request.method == "POST":
            wait = consume_attempt("admin_ip", request.META.get("REMOTE_ADDR", "unknown"))
            if wait:
                return HttpResponse(
                    "Too many attempts. Try again later.",
                    status=429,
                    headers={"Retry-After": str(wait), "Cache-Control": "no-store"},
                )
        return super().login(request, extra_context)
