from django.db import migrations

INSTALL = """
CREATE FUNCTION research_protect_consent_event() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Research consent events are append-only.' USING ERRCODE = '23514';
END;
$$;
CREATE TRIGGER research_consent_event_guard
BEFORE UPDATE ON research_researchconsentevent
FOR EACH ROW EXECUTE FUNCTION research_protect_consent_event();
"""

UNINSTALL = """
DROP TRIGGER research_consent_event_guard ON research_researchconsentevent;
DROP FUNCTION research_protect_consent_event();
"""


def install(apps, schema_editor):
    marker = apps.get_model("research", "ResearchPrivacyMarker")
    marker.objects.using(schema_editor.connection.alias).get_or_create(pk=1)
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(INSTALL)


def uninstall(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(UNINSTALL)


class Migration(migrations.Migration):
    dependencies = [("research", "0002_researchprivacymarker")]
    operations = [migrations.RunPython(install, uninstall)]
