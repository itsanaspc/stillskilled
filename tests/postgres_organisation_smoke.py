"""Verify Phase 7 against the configured local PostgreSQL server in a disposable schema."""

# ruff: noqa: E402
# Models and the REST client need Django's app registry and settings loaded first.

import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")

import django

django.setup()

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, connection, connections, transaction
from django.test import override_settings
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from organisations.models import Invitation, Membership, Team, TeamMembership
from organisations.services import claim_invitation, create_workspace, issue_invitation


def assert_rejected(action):
    try:
        with transaction.atomic():
            action()
            with connection.cursor() as cursor:
                cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
    except IntegrityError:
        return
    raise AssertionError("Expected PostgreSQL to reject the integrity violation")


@override_settings(ALLOWED_HOSTS=["testserver"], SECURE_SSL_REDIRECT=False)
def verify():
    users = get_user_model().objects
    founder = users.create_user("owner@example.test", first_name="Founder")
    recipient = users.create_user("recipient@example.test", first_name="Recipient")
    outsider = users.create_user("outsider@example.test", first_name="Outsider")
    org, owner = create_workspace(founder, {"name": "Coast", "slug": "coast", "kind": "company"})
    foreign, foreign_member = create_workspace(
        outsider,
        {
            "name": "Forest",
            "slug": "forest",
            "kind": "training",
        },
    )
    team = Team.objects.create(organisation=org, name="Platform")
    with transaction.atomic():
        invitation, token = issue_invitation(
            org,
            owner,
            {
                "email": recipient.email,
                "role": "member",
                "team": team.pk,
                "expires_hours": 72,
            },
        )

    barrier = Barrier(2)

    def claim():
        try:
            barrier.wait(timeout=10)
            claim_invitation(recipient, token)
            return "pending"
        except ValidationError:
            return "consumed"
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as executor:
        assert sorted(executor.map(lambda _: claim(), range(2))) == ["consumed", "pending"]
    assert Membership.objects.filter(organisation=org, user=recipient).count() == 1
    assert Invitation.objects.get(pk=invitation.pk).accepted_at is not None
    assert_rejected(lambda: TeamMembership.objects.create(team=team, member=foreign_member))
    assert_rejected(lambda: Membership.objects.filter(pk=owner.pk).update(role="admin"))
    assert_rejected(lambda: Team.objects.filter(pk=team.pk).update(organisation=foreign))

    base = f"/api/v1/organisations/{org.pk}/"
    member = Membership.objects.get(organisation=org, user=recipient)
    client = APIClient(enforce_csrf_checks=True)
    client.force_login(recipient)
    assert client.get(base + "dashboard/").status_code == 404
    client.force_login(outsider)
    assert client.get(base + "reports/").status_code == 404
    client.force_login(founder)
    csrf = client.get("/api/v1/auth/csrf/").json()["csrf_token"]
    assert (
        client.post(
            base + f"members/{member.pk}/activate/",
            {"identity_confirmed": True},
            format="json",
            HTTP_X_CSRFTOKEN=csrf,
        ).status_code
        == 200
    )
    assert client.get(base + "dashboard/").json()["active_members"] == 2
    assert (
        client.post(
            base + "ownership/transfer/",
            {"member": member.pk},
            format="json",
            HTTP_X_CSRFTOKEN=csrf,
        ).status_code
        == 204
    )
    assert Membership.objects.get(pk=member.pk).role == "owner"
    assert Membership.objects.get(pk=owner.pk).role == "admin"
    print(
        "Concurrent single-use claim, mandatory activation, tenant isolation, explicit relationship guards and ownership transfer verified."
    )


def main():
    if connection.vendor != "postgresql":
        raise RuntimeError("Use the local PostgreSQL settings.")
    schema = "p7_smoke_" + uuid4().hex
    quoted = connection.ops.quote_name(schema)
    original = dict(connection.settings_dict["OPTIONS"])
    with connection.cursor() as cursor:
        cursor.execute(f"CREATE SCHEMA {quoted}")
        cursor.execute("SHOW server_version")
        print(f"PostgreSQL {cursor.fetchone()[0]} · isolated Phase 7 schema")
    connection.close()
    connection.settings_dict["OPTIONS"] = {**original, "options": f"-c search_path={schema}"}
    try:
        call_command("migrate", interactive=False, verbosity=0)
        verify()
    finally:
        connections.close_all()
        connection.settings_dict["OPTIONS"] = original
        with connection.cursor() as cursor:
            cursor.execute(f"DROP SCHEMA {quoted} CASCADE")
        connection.close()
        print("Removed the isolated schema and all synthetic records.")


if __name__ == "__main__":
    main()
