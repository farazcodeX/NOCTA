from django.db import migrations


SQL = """
CREATE FUNCTION nocta_moderation_append_only() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'moderation audit is append-only'; END;
$$;
CREATE TRIGGER moderation_audit_immutable BEFORE UPDATE OR DELETE ON moderation_auditevent
FOR EACH ROW EXECUTE FUNCTION nocta_moderation_append_only();
CREATE TRIGGER moderation_legacy_audit_immutable BEFORE UPDATE OR DELETE ON moderation_moderationaction
FOR EACH ROW EXECUTE FUNCTION nocta_moderation_append_only();
"""
REVERSE = """
DROP TRIGGER moderation_audit_immutable ON moderation_auditevent;
DROP TRIGGER moderation_legacy_audit_immutable ON moderation_moderationaction;
DROP FUNCTION nocta_moderation_append_only();
"""


def preserve_reports(apps, schema_editor):
    Report = apps.get_model("moderation", "Report")
    Case = apps.get_model("moderation", "Case")
    for report in Report.objects.filter(case__isnull=True).iterator():
        case = Case.objects.create(
            category=report.reason,
            state=report.status,
            track_id=report.track_id,
            playlist_id=report.playlist_id,
            account_id=report.account_id,
        )
        report.case = case
        report.save(update_fields=["case"])


class Migration(migrations.Migration):
    dependencies = [("moderation", "0002_accountenforcement_appeal_auditevent_case_and_more")]
    operations = [
        migrations.RunPython(preserve_reports, migrations.RunPython.noop),
        migrations.RunSQL(SQL, REVERSE),
    ]
