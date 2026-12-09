from time import sleep

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import OperationalError, connection
from django.db.migrations.executor import MigrationExecutor

from assessments.models import AdaptiveBankItem, AssessmentVersion, Question
from learning.models import ActivityTemplate, Prerequisite, Resource
from skills.models import Skill

LOCK_ID = 4181390447084141623
SEEDS = (
    "seed_skill_catalogue",
    "seed_assessments",
    "seed_expanded_assessments",
    "seed_adaptive_assessments",
    "seed_learning",
)
GUARDS = {
    ("assessments_assessmentversion", "assessment_published_version_guard"),
    ("assessments_adaptiveattempt", "adaptive_attempt_guard"),
    ("organisations_teammembership", "org_tenant_link"),
    ("organisations_membership", "org_must_have_owner"),
}


def verify_release():
    migration = MigrationExecutor(connection)
    migration.loader.check_consistent_history(connection)
    if migration.migration_plan(migration.loader.graph.leaf_nodes()):
        raise CommandError("Database has unapplied migrations. Run prepare_release --initialize.")

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT relation.relname, trigger.tgname
            FROM pg_trigger trigger
            JOIN pg_class relation ON relation.oid = trigger.tgrelid
            JOIN pg_namespace namespace ON namespace.oid = relation.relnamespace
            WHERE namespace.nspname = current_schema()
              AND trigger.tgname = ANY(%s)
              AND trigger.tgenabled IN ('O', 'A')
        """,
            [sorted({name for _, name in GUARDS})],
        )
        if not GUARDS <= set(cursor.fetchall()):
            raise CommandError("Required PostgreSQL release guards are missing or disabled.")

    catalogue = (
        (Skill.objects.filter(source=Skill.Source.SYSTEM), 54),
        (AssessmentVersion.objects.filter(status="published"), 57),
        (Question.objects.all(), 237),
        (AdaptiveBankItem.objects.all(), 120),
        (Resource.objects.all(), 45),
        (ActivityTemplate.objects.all(), 45),
        (Prerequisite.objects.all(), 9),
    )
    if any(
        rows.order_by().values("pk")[minimum - 1 : minimum].count() == 0
        for rows, minimum in catalogue
    ):
        raise CommandError("The release catalogue is incomplete. Run prepare_release --initialize.")


class Command(BaseCommand):
    help = "Initialize a fresh direct PostgreSQL database, or check an initialized release without writing."

    def add_arguments(self, parser):
        mode = parser.add_mutually_exclusive_group(required=True)
        mode.add_argument("--initialize", action="store_true")
        mode.add_argument("--check-only", action="store_true")

    def handle(self, *args, **options):
        if connection.vendor != "postgresql":
            raise CommandError("Release initialization requires PostgreSQL.")
        if options["initialize"]:
            if "-pooler." in connection.settings_dict["HOST"].lower():
                raise CommandError("Use the direct PostgreSQL connection for initialization.")
            self.initialize()
        else:
            self.check_connection()
        self.stdout.write(self.style.SUCCESS("Release schema, guards and catalogue verified."))

    def check_connection(self):
        for attempt in range(3):
            try:
                verify_release()
                return
            except OperationalError:
                connection.close()
                if attempt == 2:
                    raise CommandError(
                        "PostgreSQL is unavailable. Check the connection configuration."
                    ) from None
                sleep(2)

    def initialize(self):
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_try_advisory_lock(%s)", [LOCK_ID])
            if not cursor.fetchone()[0]:
                raise CommandError("Another release initialization is running.")
        try:
            call_command("migrate", interactive=False)
            for seed in SEEDS:
                call_command(seed)
            verify_release()
        finally:
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_advisory_unlock(%s)", [LOCK_ID])
