from django.apps import AppConfig
from django.contrib.admin.apps import AdminConfig


class PlatformAdminConfig(AdminConfig):
    default = False
    default_site = "core.admin.PlatformAdminSite"


class CoreConfig(AppConfig):
    name = "core"
