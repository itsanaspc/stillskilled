from django.core.management.base import BaseCommand, CommandError
from django.db import connection


class Command(BaseCommand):
    help = "Verify the dedicated PostgreSQL role, database and schema access without writing data."

    def add_arguments(self, parser):
        parser.add_argument("--require-schema", action="store_true")

    def handle(self, *args, **options):
        if connection.vendor != "postgresql":
            raise CommandError("Database verification requires the PostgreSQL settings module.")
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT current_database(), current_user, current_schema(), inet_server_port(),
                       current_setting('server_version'), rolsuper,
                       has_database_privilege(current_user, current_database(), 'CONNECT'),
                       has_schema_privilege(current_user, current_schema(), 'USAGE'),
                       has_schema_privilege(current_user, current_schema(), 'CREATE')
                FROM pg_roles WHERE rolname = current_user
            """)
            database, role, schema, port, version, superuser, connect, usage, create = (
                cursor.fetchone()
            )
            if (database, role) != ("skillexpiry_db", "skillexpiry_user") or superuser:
                raise CommandError("Connection must use skillexpiry_user on skillexpiry_db.")
            if not all((connect, usage, create)):
                raise CommandError(
                    "The dedicated role requires CONNECT, schema USAGE and schema CREATE."
                )
            self.stdout.write(
                f"PostgreSQL {version} on port {port}: {database} as {role}; "
                f"CONNECT, USAGE and CREATE confirmed on the selected database/schema ({schema})."
            )
            if options["require_schema"]:
                constraints = connection.introspection.get_constraints(cursor, "accounts_user")
                email_index = constraints.get("accounts_user_email_lower_unique", {})
                if not email_index.get("unique") or not constraints.get(
                    "accounts_user_pkey", {}
                ).get("primary_key"):
                    raise CommandError(
                        "The expected user primary key and case-insensitive email index are missing."
                    )
                self.stdout.write(
                    "Account primary key and case-insensitive email uniqueness verified."
                )
