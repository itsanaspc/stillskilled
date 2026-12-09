# ruff: noqa: E402
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd() / "backend"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.test")
import django

django.setup()
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from organisations.models import Team
from organisations.services import create_workspace

call_command("migrate", verbosity=0)
user = get_user_model().objects.create_user("performance@example.test")
org, _ = create_workspace(
    user, {"name": "Performance test", "slug": "performance-test", "kind": "company"}
)
client = APIClient()
client.force_authenticate(user)
for count in (1, 20):
    Team.objects.bulk_create(
        Team(organisation=org, name=f"Team {index}") for index in range(Team.objects.count(), count)
    )
    with CaptureQueriesContext(connection) as captured:
        response = client.get(f"/api/v1/organisations/{org.id}/teams/")
        assert response.status_code == 200 and response.json()["count"] == count
    print(f"{count} teams: {len(captured)} SQL queries")
