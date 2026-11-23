from datetime import date

from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from .models import RightsDecision, TrackRightsRecord

BLOCKING = {"disputed", "revoked", "expired"}


def current_record(track):
    return track.rights_records.order_by("-version").first()


def statement_expired(answers):
    expiry = answers.get("expires_on")
    return bool(expiry and date.fromisoformat(expiry) <= timezone.now().date())


def block_status(track, record):
    if record is None:
        return None
    latest = (
        RightsDecision.objects.filter(record__track=track, kind__in=BLOCKING | {"resolved"})
        .order_by("-record__version", "-sequence")
        .values_list("kind", flat=True)
        .first()
    )
    if latest in BLOCKING:
        return latest
    if statement_expired(record.answers):
        return "expired"
    return None


def effective_status(track, record):
    blocked = block_status(track, record)
    if blocked:
        return blocked
    if record is None:
        return TrackRightsRecord.Source.UNDECLARED
    if record.decisions.filter(kind="reviewed").exists():
        return "reviewed"
    return record.source


def require_playback_rights(track, asset):
    record = current_record(track)
    if block_status(track, record) or (
        record and record.media_version_id != asset.active_version_id
    ):
        raise PermissionDenied("Playback unavailable")


def require_publication_rights(track, asset):
    record = current_record(track)
    if block_status(track, record):
        raise ValidationError(
            {"status": "Publication is unavailable under the current rights status"}
        )
    if (
        record
        and record.media_version_id == asset.active_version_id
        and (
            record.source == TrackRightsRecord.Source.LEGACY
            or record.source == TrackRightsRecord.Source.DECLARED
            and record.accepted_at
            and record.declared_by_id == track.owner_id
        )
    ):
        return
    raise ValidationError(
        {"status": "Accept a rights declaration for the active audio before publishing"}
    )
