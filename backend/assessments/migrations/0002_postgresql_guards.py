from django.db import migrations

INSTALL = """
CREATE FUNCTION assessment_protect_published_snapshot() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF OLD.status <> 'draft' THEN
            RAISE EXCEPTION 'Published assessment versions cannot be deleted.' USING ERRCODE = '23514';
        END IF;
        RETURN OLD;
    END IF;

    IF OLD.status <> 'draft' AND (
        (to_jsonb(NEW) - ARRAY['status', 'updated_at']) IS DISTINCT FROM
        (to_jsonb(OLD) - ARRAY['status', 'updated_at'])
        OR (NEW.status <> OLD.status AND NOT (OLD.status = 'published' AND NEW.status = 'retired'))
    ) THEN
        RAISE EXCEPTION 'Published assessment versions are immutable.' USING ERRCODE = '23514';
    END IF;

    RETURN NEW;
END;
$$;
CREATE TRIGGER assessment_published_version_guard
BEFORE UPDATE OR DELETE ON assessments_assessmentversion
FOR EACH ROW EXECUTE FUNCTION assessment_protect_published_snapshot();

CREATE FUNCTION assessment_check_evidence_origin() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'UPDATE' AND OLD.source = 'assessment' AND NEW IS DISTINCT FROM OLD THEN
        RAISE EXCEPTION 'Assessment evidence is immutable.' USING ERRCODE = '23514';
    END IF;

    IF NEW.source = 'assessment' AND NOT EXISTS (
        SELECT 1 FROM assessments_assessmentresult AS result
        JOIN assessments_assessmentattempt AS attempt ON attempt.id = result.attempt_id
        WHERE result.id = NEW.assessment_result_id AND attempt.user_skill_id = NEW.user_skill_id
          AND round(result.percentage) = NEW.value AND result.completed_at = NEW.measured_at
    ) THEN
        RAISE EXCEPTION 'Assessment evidence must match its result.' USING ERRCODE = '23514';
    END IF;

    RETURN NEW;
END;
$$;
CREATE TRIGGER assessment_evidence_origin_guard
BEFORE INSERT OR UPDATE ON skills_competencyevidence
FOR EACH ROW EXECUTE FUNCTION assessment_check_evidence_origin();
"""

UNINSTALL = """
DROP TRIGGER assessment_evidence_origin_guard ON skills_competencyevidence;
DROP FUNCTION assessment_check_evidence_origin();
DROP TRIGGER assessment_published_version_guard ON assessments_assessmentversion;
DROP FUNCTION assessment_protect_published_snapshot();
"""


def install(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(INSTALL)


def uninstall(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(UNINSTALL)


class Migration(migrations.Migration):
    dependencies = [
        ("assessments", "0001_initial"),
        ("skills", "0002_competencyevidence_assessment_result_and_more"),
    ]
    operations = [migrations.RunPython(install, uninstall)]
