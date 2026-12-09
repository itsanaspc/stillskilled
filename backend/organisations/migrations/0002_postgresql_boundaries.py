from django.db import migrations

GUARD = """
CREATE FUNCTION org_check_tenant_link() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE tenant uuid;
BEGIN
  CASE TG_TABLE_NAME
    WHEN 'organisations_teammembership' THEN
      SELECT organisation_id INTO tenant FROM organisations_team WHERE id = NEW.team_id;
      IF tenant IS DISTINCT FROM (SELECT organisation_id FROM organisations_membership WHERE id = NEW.member_id) THEN
        RAISE EXCEPTION 'Team membership must remain in one organisation' USING ERRCODE = '23514';
      END IF;
    WHEN 'organisations_memberjobrole' THEN
      SELECT organisation_id INTO tenant FROM organisations_jobrole WHERE id = NEW.job_role_id;
      IF tenant IS DISTINCT FROM (SELECT organisation_id FROM organisations_membership WHERE id = NEW.member_id) THEN
        RAISE EXCEPTION 'Job role assignment must remain in one organisation' USING ERRCODE = '23514';
      END IF;
    WHEN 'organisations_requirement' THEN
      IF (NEW.team_id IS NOT NULL AND NEW.organisation_id IS DISTINCT FROM
          (SELECT organisation_id FROM organisations_team WHERE id = NEW.team_id))
        OR (NEW.job_role_id IS NOT NULL AND NEW.organisation_id IS DISTINCT FROM
          (SELECT organisation_id FROM organisations_jobrole WHERE id = NEW.job_role_id))
        OR NOT EXISTS (SELECT 1 FROM skills_skill WHERE id = NEW.skill_id AND source = 'system') THEN
        RAISE EXCEPTION 'Invalid organisation requirement scope' USING ERRCODE = '23514';
      END IF;
      IF TG_OP = 'UPDATE' AND ROW(NEW.skill_id, NEW.team_id, NEW.job_role_id)
          IS DISTINCT FROM ROW(OLD.skill_id, OLD.team_id, OLD.job_role_id) THEN
        RAISE EXCEPTION 'Requirement scope is immutable' USING ERRCODE = '23514';
      END IF;
    WHEN 'organisations_invitation' THEN
      IF (NEW.team_id IS NOT NULL AND NEW.organisation_id IS DISTINCT FROM
          (SELECT organisation_id FROM organisations_team WHERE id = NEW.team_id))
        OR (NEW.accepted_member_id IS NOT NULL AND NEW.organisation_id IS DISTINCT FROM
          (SELECT organisation_id FROM organisations_membership WHERE id = NEW.accepted_member_id)) THEN
        RAISE EXCEPTION 'Invalid organisation invitation scope' USING ERRCODE = '23514';
      END IF;
    WHEN 'organisations_assignment' THEN
      SELECT organisation_id INTO tenant FROM organisations_membership WHERE id = NEW.member_id;
      IF tenant IS DISTINCT FROM (
          SELECT r.organisation_id FROM organisations_requirementversion v
          JOIN organisations_requirement r ON r.id = v.requirement_id WHERE v.id = NEW.requirement_version_id)
        OR (NEW.team_id IS NOT NULL AND tenant IS DISTINCT FROM
          (SELECT organisation_id FROM organisations_team WHERE id = NEW.team_id)) THEN
        RAISE EXCEPTION 'Invalid organisation assignment scope' USING ERRCODE = '23514';
      END IF;
    WHEN 'organisations_evidencegrant' THEN
      IF (SELECT user_id FROM organisations_membership WHERE id = NEW.member_id)
         IS DISTINCT FROM (SELECT a.user_id FROM assessments_assessmentresult r
           JOIN assessments_assessmentattempt a ON a.id = r.attempt_id WHERE r.id = NEW.result_id) THEN
        RAISE EXCEPTION 'Evidence must belong to the membership account' USING ERRCODE = '23514';
      END IF;
  END CASE;
  RETURN NEW;
END $$;

CREATE FUNCTION org_prevent_scope_move() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.organisation_id IS DISTINCT FROM OLD.organisation_id THEN
    RAISE EXCEPTION 'The organisation relation is immutable' USING ERRCODE = '23514';
  END IF;
  RETURN NEW;
END $$;

CREATE FUNCTION org_protect_membership_identity() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.user_id IS DISTINCT FROM OLD.user_id THEN
    RAISE EXCEPTION 'The membership account is immutable' USING ERRCODE = '23514';
  END IF;
  RETURN NEW;
END $$;

CREATE FUNCTION org_protect_requirement_version() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'Create a new version to change requirement thresholds' USING ERRCODE = '23514';
END $$;

CREATE FUNCTION org_check_owner() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE tenant uuid;
BEGIN
  IF TG_TABLE_NAME = 'organisations_organisation' THEN tenant := NEW.id;
  ELSIF TG_OP = 'DELETE' THEN tenant := OLD.organisation_id;
  ELSE tenant := NEW.organisation_id;
  END IF;
  IF EXISTS (SELECT 1 FROM organisations_organisation WHERE id = tenant) AND NOT EXISTS (
      SELECT 1 FROM organisations_membership WHERE organisation_id = tenant AND role = 'owner' AND state = 'active'
  ) THEN
    RAISE EXCEPTION 'Organisation requires an active owner' USING ERRCODE = '23514';
  END IF;
  RETURN NULL;
END $$;
"""
LINKS = (
    "teammembership",
    "memberjobrole",
    "requirement",
    "invitation",
    "assignment",
    "evidencegrant",
)
ROOTS = ("membership", "jobrole", "team", "requirement", "invitation")
EXTRA = (
    ("membership", "org_identity", "BEFORE UPDATE", "", "org_protect_membership_identity"),
    (
        "requirementversion",
        "org_version_immutable",
        "BEFORE UPDATE OR DELETE",
        "",
        "org_protect_requirement_version",
    ),
    (
        "organisation",
        "org_must_have_owner",
        "AFTER INSERT",
        "DEFERRABLE INITIALLY DEFERRED",
        "org_check_owner",
    ),
    (
        "membership",
        "org_must_have_owner",
        "AFTER INSERT OR UPDATE OR DELETE",
        "DEFERRABLE INITIALLY DEFERRED",
        "org_check_owner",
    ),
)


def install(apps, editor):
    if editor.connection.vendor != "postgresql":
        return
    editor.execute(GUARD)
    for table in LINKS:
        editor.execute(
            f"CREATE TRIGGER org_tenant_link BEFORE INSERT OR UPDATE ON organisations_{table} FOR EACH ROW EXECUTE FUNCTION org_check_tenant_link()"
        )
    for table in ROOTS:
        editor.execute(
            f"CREATE TRIGGER org_scope_fixed BEFORE UPDATE ON organisations_{table} FOR EACH ROW EXECUTE FUNCTION org_prevent_scope_move()"
        )
    for table, name, when, defer, function in EXTRA:
        constraint = "CONSTRAINT " if defer else ""
        editor.execute(
            f"CREATE {constraint}TRIGGER {name} {when} ON organisations_{table} {defer} FOR EACH ROW EXECUTE FUNCTION {function}()"
        )


def uninstall(apps, editor):
    if editor.connection.vendor != "postgresql":
        return
    for table, name, *_ in EXTRA:
        editor.execute(f"DROP TRIGGER {name} ON organisations_{table}")
    for table in ROOTS:
        editor.execute(f"DROP TRIGGER org_scope_fixed ON organisations_{table}")
    for table in LINKS:
        editor.execute(f"DROP TRIGGER org_tenant_link ON organisations_{table}")
    for function in (
        "org_check_tenant_link",
        "org_prevent_scope_move",
        "org_protect_membership_identity",
        "org_protect_requirement_version",
        "org_check_owner",
    ):
        editor.execute(f"DROP FUNCTION {function}()")


class Migration(migrations.Migration):
    dependencies = [("organisations", "0001_initial")]
    operations = [migrations.RunPython(install, uninstall)]
