from django.db import migrations

INSTALL = """
CREATE FUNCTION retention_protect_configuration() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Published retention configuration is immutable.' USING ERRCODE = '23514';
END;
$$;
CREATE TRIGGER retention_configuration_guard
BEFORE UPDATE OR DELETE ON retention_retentionconfiguration
FOR EACH ROW EXECUTE FUNCTION retention_protect_configuration();

CREATE FUNCTION retention_check_snapshot() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'UPDATE' THEN
        IF (to_jsonb(NEW) - 'baseline_evidence_id') IS DISTINCT FROM
           (to_jsonb(OLD) - 'baseline_evidence_id')
           OR (NEW.baseline_evidence_id IS DISTINCT FROM OLD.baseline_evidence_id AND
               NEW.baseline_evidence_id IS NOT NULL) THEN
            RAISE EXCEPTION 'Retention snapshots are immutable.' USING ERRCODE = '23514';
        END IF;
        RETURN NEW;
    END IF;

    IF NEW.calculation_day <> (NEW.calculated_at AT TIME ZONE 'UTC')::date THEN
        RAISE EXCEPTION 'Retention snapshot date must be UTC.' USING ERRCODE = '23514';
    END IF;

    IF NEW.index IS NOT NULL AND (
        NEW.baseline_evidence_id IS NULL OR NOT EXISTS (
            SELECT 1 FROM skills_competencyevidence AS evidence
            WHERE evidence.id = NEW.baseline_evidence_id
              AND evidence.source = 'assessment'
              AND evidence.user_skill_id = NEW.user_skill_id
              AND evidence.measured_at <= NEW.calculated_at
              AND NEW.inputs->'baseline'->>'evidence_id' = evidence.id::text
        )
    ) THEN
        RAISE EXCEPTION 'Retention snapshot must reference its qualifying evidence.' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER retention_snapshot_guard
BEFORE INSERT OR UPDATE ON retention_skillretentionsnapshot
FOR EACH ROW EXECUTE FUNCTION retention_check_snapshot();
"""

UNINSTALL = """
DROP TRIGGER retention_snapshot_guard ON retention_skillretentionsnapshot;
DROP FUNCTION retention_check_snapshot();
DROP TRIGGER retention_configuration_guard ON retention_retentionconfiguration;
DROP FUNCTION retention_protect_configuration();
"""


def install(apps, schema_editor):
    config = apps.get_model("retention", "RetentionConfiguration")
    config.objects.using(schema_editor.connection.alias).create(
        change_reason="Initial uncalibrated product assumptions",
    )
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(INSTALL)


def uninstall(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(UNINSTALL)
    config = apps.get_model("retention", "RetentionConfiguration")
    config.objects.using(schema_editor.connection.alias).filter(
        change_reason="Initial uncalibrated product assumptions",
        skillretentionsnapshot__isnull=True,
    ).delete()


class Migration(migrations.Migration):
    dependencies = [("retention", "0001_initial")]
    operations = [migrations.RunPython(install, uninstall)]
