"""Make the audit log insert-only in PostgreSQL itself (PMP 5.7, 12.2), not only in the ORM.

TRUNCATE stays possible for the table owner: `seed_data --reset` and the test runner need it.
"""

from django.db import migrations

CREATE = """
CREATE FUNCTION bb_audit_insert_only() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Audit log entries are insert-only';
END;
$$;
CREATE TRIGGER bb_audit_insert_only BEFORE UPDATE OR DELETE ON bb_audit_entry
    FOR EACH ROW EXECUTE FUNCTION bb_audit_insert_only();
"""
DROP = """
DROP TRIGGER bb_audit_insert_only ON bb_audit_entry;
DROP FUNCTION bb_audit_insert_only();
"""


def _run(sql):
    def inner(apps, schema_editor):
        if schema_editor.connection.vendor == "postgresql":
            schema_editor.execute(sql, params=None)

    return inner


class Migration(migrations.Migration):
    dependencies = [("audit", "0001_initial")]
    operations = [migrations.RunPython(_run(CREATE), _run(DROP))]
