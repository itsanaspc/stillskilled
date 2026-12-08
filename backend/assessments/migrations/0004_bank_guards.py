from django.db import migrations

INSTALL = """
CREATE FUNCTION assessment_protect_locked_question() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF OLD.is_locked THEN
            RAISE EXCEPTION 'Published question versions cannot be deleted.' USING ERRCODE = '23514';
        END IF;
        RETURN OLD;
    END IF;
    IF OLD.is_locked AND NEW IS DISTINCT FROM OLD THEN
        RAISE EXCEPTION 'Published question versions are immutable.' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER assessment_locked_question_guard BEFORE UPDATE OR DELETE ON assessments_questionversion
FOR EACH ROW EXECUTE FUNCTION assessment_protect_locked_question();

CREATE FUNCTION assessment_protect_locked_membership() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    left_id bigint;
    right_id bigint;
BEGIN
    IF TG_TABLE_NAME = 'assessments_questionoption' THEN
        IF TG_OP <> 'INSERT' THEN left_id := OLD.question_version_id; END IF;
        IF TG_OP <> 'DELETE' THEN right_id := NEW.question_version_id; END IF;
        IF EXISTS (SELECT 1 FROM assessments_questionversion WHERE id IN (left_id, right_id) AND is_locked) THEN
            RAISE EXCEPTION 'Published question options are immutable.' USING ERRCODE = '23514';
        END IF;
    ELSE
        IF TG_OP <> 'INSERT' THEN left_id := OLD.assessment_version_id; END IF;
        IF TG_OP <> 'DELETE' THEN right_id := NEW.assessment_version_id; END IF;
        IF EXISTS (SELECT 1 FROM assessments_assessmentversion WHERE id IN (left_id, right_id) AND status <> 'draft') THEN
            RAISE EXCEPTION 'Published question membership is immutable.' USING ERRCODE = '23514';
        END IF;
    END IF;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER assessment_locked_option_guard BEFORE INSERT OR UPDATE OR DELETE ON assessments_questionoption
FOR EACH ROW EXECUTE FUNCTION assessment_protect_locked_membership();
CREATE TRIGGER assessment_locked_item_guard BEFORE INSERT OR UPDATE OR DELETE ON assessments_assessmentitem
FOR EACH ROW EXECUTE FUNCTION assessment_protect_locked_membership();
"""

UNINSTALL = """
DROP TRIGGER assessment_locked_item_guard ON assessments_assessmentitem;
DROP TRIGGER assessment_locked_option_guard ON assessments_questionoption;
DROP FUNCTION assessment_protect_locked_membership();
DROP TRIGGER assessment_locked_question_guard ON assessments_questionversion;
DROP FUNCTION assessment_protect_locked_question();
"""


def install(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(INSTALL)


def uninstall(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(UNINSTALL)


class Migration(migrations.Migration):
    dependencies = [("assessments", "0003_assessmentversion_form_group_and_more")]
    operations = [migrations.RunPython(install, uninstall)]
