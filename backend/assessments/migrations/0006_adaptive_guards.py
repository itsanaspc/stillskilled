from django.db import migrations, models

INSTALL = """
CREATE FUNCTION adaptive_protect_attempt() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.status <> 'in_progress' AND NEW IS DISTINCT FROM OLD THEN
        RAISE EXCEPTION 'Finalized adaptive attempts are immutable.' USING ERRCODE = '23514';
    END IF;
    IF ROW(NEW.id, NEW.user_skill_id, NEW.skill_name, NEW.started_at, NEW.expires_at,
           NEW.policy, NEW.pool, NEW.context)
       IS DISTINCT FROM
       ROW(OLD.id, OLD.user_skill_id, OLD.skill_name, OLD.started_at, OLD.expires_at,
           OLD.policy, OLD.pool, OLD.context) THEN
        RAISE EXCEPTION 'Adaptive attempt configuration is immutable.' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER adaptive_attempt_guard BEFORE UPDATE ON assessments_adaptiveattempt
FOR EACH ROW EXECUTE FUNCTION adaptive_protect_attempt();

CREATE FUNCTION adaptive_protect_assignment() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    run record;
    maximum integer;
BEGIN
    IF TG_OP = 'UPDATE' THEN
        IF NEW IS NOT DISTINCT FROM OLD THEN RETURN NEW; END IF;
        IF OLD.answered_at IS NOT NULL OR
           ROW(NEW.id, NEW.attempt_id, NEW.token, NEW.position, NEW.identity, NEW.audit)
           IS DISTINCT FROM
           ROW(OLD.id, OLD.attempt_id, OLD.token, OLD.position, OLD.identity, OLD.audit) THEN
            RAISE EXCEPTION 'Adaptive assignments and finalized answers are immutable.'
                USING ERRCODE = '23514';
        END IF;
    ELSIF NEW.answered_at IS NOT NULL THEN
        RAISE EXCEPTION 'An adaptive question must be assigned before it is answered.'
            USING ERRCODE = '23514';
    END IF;

    SELECT * INTO run FROM assessments_adaptiveattempt WHERE id = NEW.attempt_id FOR UPDATE;
    SELECT (item->>'marks')::integer INTO maximum
    FROM jsonb_array_elements(run.pool) AS item WHERE item->>'identity' = NEW.identity;

    IF run.status IS DISTINCT FROM 'in_progress' OR maximum IS NULL
       OR NEW.position > (run.policy->>'maximum')::integer
       OR (NEW.answered_at IS NOT NULL AND
           (NEW.answered_at < run.started_at OR NEW.answered_at >= run.expires_at
            OR NEW.awarded_marks > maximum)) THEN
        RAISE EXCEPTION 'Invalid assignment or response for this adaptive attempt.'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER adaptive_assignment_guard BEFORE INSERT OR UPDATE ON assessments_adaptiveassignment
FOR EACH ROW EXECUTE FUNCTION adaptive_protect_assignment();
"""

UNINSTALL = """
DROP TRIGGER adaptive_assignment_guard ON assessments_adaptiveassignment;
DROP FUNCTION adaptive_protect_assignment();
DROP TRIGGER adaptive_attempt_guard ON assessments_adaptiveattempt;
DROP FUNCTION adaptive_protect_attempt();
"""


def install(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(INSTALL)


def uninstall(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(UNINSTALL)


class Migration(migrations.Migration):
    dependencies = [("assessments", "0005_adaptive_assessments")]
    operations = [
        migrations.AddConstraint(
            model_name="adaptiveassignment",
            constraint=models.UniqueConstraint(
                fields=("attempt",),
                condition=models.Q(answered_at__isnull=True),
                name="adaptive_one_pending_question",
            ),
        ),
        migrations.RunPython(install, uninstall),
    ]
