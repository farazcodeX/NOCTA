from django.db import migrations
from django.db.migrations.exceptions import IrreversibleError

BATCH = 1000


def seed(apps, schema_editor):
    Track = apps.get_model("catalog", "Track")
    Asset = apps.get_model("audio", "AudioAsset")
    Record = apps.get_model("rights", "TrackRightsRecord")
    alias = schema_editor.connection.alias
    remaining = Track.objects.using(alias).order_by("pk")
    cursor = None
    while True:
        batch = remaining.filter(pk__gt=cursor) if cursor is not None else remaining
        ids = list(batch.values_list("pk", flat=True)[:BATCH])
        if not ids:
            return
        existing = set(
            Record.objects.using(alias).filter(track_id__in=ids).values_list("track_id", flat=True)
        )
        active = dict(
            Asset.objects.using(alias)
            .filter(track_id__in=ids)
            .values_list("track_id", "active_version_id")
        )
        Record.objects.using(alias).bulk_create(
            [
                Record(
                    track_id=pk,
                    version=1,
                    source="legacy_unverified",
                    media_version_id=active.get(pk),
                )
                for pk in ids
                if pk not in existing
            ],
            batch_size=BATCH,
        )
        cursor = ids[-1]


def guard_reverse(apps, schema_editor):
    alias = schema_editor.connection.alias
    records = apps.get_model("rights", "TrackRightsRecord").objects.using(alias)
    if (
        records.exclude(source="legacy_unverified", version=1, accepted_at__isnull=True).exists()
        or apps.get_model("rights", "UploadRightsDeclaration").objects.using(alias).exists()
        or apps.get_model("rights", "RightsDecision").objects.using(alias).exists()
    ):
        raise IrreversibleError(
            "Rights history exists. Roll back application code with the rights tables retained."
        )


def unseed(apps, schema_editor):
    apps.get_model("rights", "TrackRightsRecord").objects.using(
        schema_editor.connection.alias
    ).filter(source="legacy_unverified", version=1).delete()


PROTECT = """
CREATE FUNCTION nocta_rights_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'rights history is append-only';
END;
$$;
CREATE TRIGGER rights_record_immutable BEFORE UPDATE OR DELETE ON rights_trackrightsrecord
FOR EACH ROW EXECUTE FUNCTION nocta_rights_immutable();
CREATE TRIGGER rights_declaration_immutable BEFORE UPDATE OR DELETE ON rights_uploadrightsdeclaration
FOR EACH ROW EXECUTE FUNCTION nocta_rights_immutable();
CREATE TRIGGER rights_decision_immutable BEFORE UPDATE OR DELETE ON rights_rightsdecision
FOR EACH ROW EXECUTE FUNCTION nocta_rights_immutable();

CREATE FUNCTION nocta_rights_validate_record() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.previous_id IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM rights_trackrightsrecord AS previous
        WHERE previous.id = NEW.previous_id AND previous.track_id = NEW.track_id
          AND previous.version = NEW.version - 1
    ) THEN
        RAISE EXCEPTION 'rights predecessor must be the previous version of this track';
    END IF;
    IF NEW.declaration_id IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM rights_uploadrightsdeclaration AS declaration
        JOIN audio_uploadsession AS upload ON upload.id = declaration.upload_id
        WHERE declaration.id = NEW.declaration_id AND upload.track_id = NEW.track_id
          AND upload.version_id = NEW.media_version_id
          AND declaration.declared_by_id = NEW.declared_by_id
    ) THEN
        RAISE EXCEPTION 'rights declaration must cover this track and media version';
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER rights_record_chain BEFORE INSERT ON rights_trackrightsrecord
FOR EACH ROW EXECUTE FUNCTION nocta_rights_validate_record();

CREATE FUNCTION nocta_rights_validate_declaration() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.accepted_at IS NULL OR NOT EXISTS (
        SELECT 1 FROM audio_uploadsession AS upload
        WHERE upload.id = NEW.upload_id AND upload.user_id = NEW.declared_by_id
    ) THEN
        RAISE EXCEPTION 'rights declaration must be accepted by the upload owner';
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER rights_declaration_owner BEFORE INSERT ON rights_uploadrightsdeclaration
FOR EACH ROW EXECUTE FUNCTION nocta_rights_validate_declaration();
"""

UNPROTECT = """
DROP TRIGGER rights_record_immutable ON rights_trackrightsrecord;
DROP TRIGGER rights_declaration_immutable ON rights_uploadrightsdeclaration;
DROP TRIGGER rights_decision_immutable ON rights_rightsdecision;
DROP TRIGGER rights_record_chain ON rights_trackrightsrecord;
DROP TRIGGER rights_declaration_owner ON rights_uploadrightsdeclaration;
DROP FUNCTION nocta_rights_immutable();
DROP FUNCTION nocta_rights_validate_record();
DROP FUNCTION nocta_rights_validate_declaration();
"""


class Migration(migrations.Migration):
    dependencies = [("rights", "0001_initial")]
    operations = [
        migrations.RunPython(seed, unseed),
        migrations.RunSQL(PROTECT, UNPROTECT),
        migrations.RunPython(migrations.RunPython.noop, guard_reverse),
    ]
