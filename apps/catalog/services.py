"""Catalog mutations. Lock actor, then tracks by ID, then playlists by ID.

Read-time policy remains authoritative after privacy or moderation changes.
No-key-update locks serialize metadata writes without blocking deferred FK
existence checks: these services never change User/Track/Playlist primary keys.
"""

from django.contrib.auth import get_user_model
from django.db import models, transaction
from django.db.models import F
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError

from .models import Playlist, PlaylistItem, Track
from apps.moderation.policy import (
    require_capability,
    require_content,
    require_no_hold,
    restricted_accounts,
)
from .policy import playlists_for, require_editor, require_owner, tracks_for


class Conflict(APIException):
    status_code = 409
    default_detail = "Playlist revision changed; reload and retry"


def lock_actor(user):
    actor = get_object_or_404(get_user_model().objects.select_for_update(no_key=True), pk=user.pk)
    if not actor.is_active:
        raise PermissionDenied("Account is inactive")
    require_capability(actor, "interaction")
    return actor


def check_artists(user, artists):
    if artists is not None:
        ids = [artist.pk for artist in artists]
        eligible = (
            get_user_model()
            .objects.filter(pk__in=ids, is_active=True)
            .exclude(pk__in=restricted_accounts())
            .filter(
                # Credit is attribution, never a permission or ownership grant.
                models.Q(private=False) | models.Q(pk=user.pk)
            )
        )
        if eligible.count() != len(ids):
            raise ValidationError({"artists": "Artist unavailable"})


def check_publication(user, data, instance=None):
    status = data.get("status", instance.status if instance else "draft")
    if status == "published":
        require_capability(user, "publish")
    if status != "published":
        return
    if not user.verified:
        raise PermissionDenied("Verify your email before publishing")
    # This is the existing pipeline's metadata boundary, not file processing.
    from apps.audio.models import AudioAsset
    from apps.rights.policy import require_publication_rights

    asset = (
        AudioAsset.objects.select_for_update(no_key=True)
        .filter(track=instance, state="ready")
        .first()
        if instance
        else None
    )
    if asset is None:
        raise ValidationError({"status": "Publishing requires a ready audio asset"})
    require_publication_rights(instance, asset)
    if instance.published_at is None:
        data["published_at"] = timezone.now()


@transaction.atomic
def create_track(user, serializer):
    from apps.rights.models import TrackRightsRecord
    from apps.rights.services import append_record

    actor = lock_actor(user)
    require_capability(actor, "upload")
    # Preserve the established verified-creator rule from M0/M2.
    if not actor.verified:
        raise PermissionDenied("Verify your email before uploading or publishing")
    check_artists(actor, serializer.validated_data.get("artists"))
    check_publication(actor, serializer.validated_data)
    track = serializer.save(owner=actor)
    append_record(track, source=TrackRightsRecord.Source.UNDECLARED)


@transaction.atomic
def update_track(user, pk, serializer):
    actor = lock_actor(user)
    track = get_object_or_404(Track.objects.select_for_update(no_key=True), pk=pk, deleted=False)
    require_owner(actor, track)
    require_content(track, "hide")
    if track.taken_down:
        raise PermissionDenied("Track is under moderation")
    was_public = track.status == "published" and track.visibility == "public"
    check_artists(actor, serializer.validated_data.get("artists"))
    check_publication(actor, serializer.validated_data, track)
    # Rebind after the lock: PATCH must not save a stale pre-lock instance.
    serializer.instance = track
    updated = serializer.save()
    if not was_public:
        from apps.social.services import publication

        publication(actor, updated)


@transaction.atomic
def create_playlist(user, serializer):
    actor = lock_actor(user)
    if serializer.validated_data.get("visibility") == "public":
        require_capability(actor, "publish")
    created = serializer.save(
        owner=actor,
        published_at=timezone.now()
        if serializer.validated_data.get("visibility") == "public"
        else None,
    )
    from apps.social.services import publication

    publication(actor, created)


@transaction.atomic
def update_playlist(user, pk, serializer):
    actor = lock_actor(user)
    playlist = get_object_or_404(
        Playlist.objects.select_for_update(no_key=True), pk=pk, deleted=False
    )
    require_owner(actor, playlist)
    require_content(playlist, "hide")
    if playlist.taken_down:
        raise PermissionDenied("Playlist is under moderation")
    was_public = playlist.visibility == "public"
    if not was_public and serializer.validated_data.get("visibility") == "public":
        require_capability(actor, "publish")
    serializer.instance = playlist
    if (
        playlist.published_at is None
        and serializer.validated_data.get("visibility", playlist.visibility) == "public"
    ):
        serializer.save(published_at=timezone.now())
    else:
        serializer.save()

    if not was_public:
        from apps.social.services import publication

        publication(actor, serializer.instance)


def compact_items(playlist, ids):
    # Retain membership UUID/addition date for surviving tracks. Delete/reinsert
    # under the playlist lock avoids transient unique-position collisions.
    previous = {item.track_id: item for item in playlist.items.all()}
    playlist.items.all().delete()
    rows = [
        PlaylistItem(id=previous[pk].pk, playlist=playlist, track_id=pk, position=i)
        if pk in previous
        else PlaylistItem(playlist=playlist, track_id=pk, position=i)
        for i, pk in enumerate(ids)
    ]
    PlaylistItem.objects.bulk_create(rows)
    for row in rows:
        if row.track_id in previous:
            row.created_at = previous[row.track_id].created_at
    if rows:
        PlaylistItem.objects.bulk_update(rows, ["created_at"])
    playlist.revision += 1
    playlist.save(update_fields=["revision", "updated_at"])


@transaction.atomic
def edit_items(user, pk, data, operation):
    actor = lock_actor(user)
    before = list(
        PlaylistItem.objects.filter(playlist_id=pk)
        .order_by("position")
        .values_list("track_id", flat=True)
    )
    requested = data.get("tracks", [data["track"]] if "track" in data else [])
    # Track-first locking is shared with deletion so appends cannot race deletion.
    list(
        Track.objects.select_for_update(no_key=True)
        .filter(pk__in=set(before + requested))
        .order_by("pk")
    )
    playlist = get_object_or_404(
        Playlist.objects.select_for_update(of=("self",), no_key=True).select_related("owner"), pk=pk
    )
    get_object_or_404(playlists_for(actor), pk=pk)
    require_editor(actor, playlist)
    require_content(playlist, "hide")
    if playlist.deleted or playlist.taken_down or not playlist.owner.is_active:
        raise PermissionDenied("Playlist is unavailable for editing")
    if playlist.revision != data["revision"]:
        raise Conflict()
    current = list(playlist.items.order_by("position").values_list("track_id", flat=True))
    eligible = set(
        tracks_for(actor)
        .filter(pk__in=set(current + requested), taken_down=False, owner__is_active=True)
        .values_list("pk", flat=True)
    )
    if any(track not in eligible for track in requested):
        raise ValidationError({"tracks": "One or more tracks are unavailable"})
    if operation == "PUT":
        result = requested
    else:
        target = data["track"]
        result = current.copy()
        if operation == "DELETE":
            if target not in result:
                raise ValidationError({"track": "Track is not in playlist"})
            result.remove(target)
        else:
            if operation == "POST" and target in result:
                raise ValidationError({"track": "Duplicate playlist track"})
            if operation == "PATCH":
                if target not in result or "position" not in data:
                    raise ValidationError({"position": "Existing track and position required"})
                result.remove(target)
            visible = [track for track in result if track in eligible]
            position = data.get("position", len(visible))
            if position > len(visible):
                raise ValidationError({"position": "Position exceeds visible playlist length"})
            anchor = visible[position] if position < len(visible) else None
            result.insert(result.index(anchor) if anchor else len(result), target)
    if len(result) > 1000 or len(result) != len(set(result)):
        raise ValidationError({"tracks": "At most 1000 distinct tracks allowed"})
    compact_items(playlist, result)
    return playlist.revision


@transaction.atomic
def change_collaborator(user, pk, target_id, *, remove=False):
    actor = lock_actor(user)
    playlist = get_object_or_404(
        Playlist.objects.select_for_update(no_key=True), pk=pk, deleted=False
    )
    require_owner(actor, playlist)
    require_content(playlist, "hide")
    if playlist.taken_down:
        raise PermissionDenied("Playlist is under moderation")
    target = get_user_model().objects.filter(pk=target_id).first()
    if not target or target.pk == actor.pk or (not remove and not target.is_active):
        raise ValidationError("Choose another active user")
    if remove:
        playlist.collaborators.remove(target)
    else:
        playlist.collaborators.add(target)


def remove_deleted_track(playlist, track):
    playlist.items.filter(track=track).delete()
    rows = list(playlist.items.order_by("position"))
    if rows:
        offset = rows[-1].position + 1
        if offset + rows[-1].position <= 2147483647:
            # Shift into a disjoint positive range, then assign dense positions.
            # Do not reinsert surviving FKs here: another track deletion may
            # hold their track locks while waiting for this playlist lock.
            playlist.items.update(position=F("position") + offset)
            for i, row in enumerate(rows):
                row.position = i
            PlaylistItem.objects.bulk_update(rows, ["position"])
        else:
            # Historical ORM-written positions may already approach int32 max.
            # Ascending downward moves consume the vacated gap safely.
            for i, row in enumerate(rows):
                if row.position != i:
                    playlist.items.filter(pk=row.pk).update(position=i)
    playlist.revision += 1
    playlist.save(update_fields=["revision", "updated_at"])


@transaction.atomic
def delete_track(user, pk):
    actor = lock_actor(user)
    track = get_object_or_404(Track.objects.select_for_update(no_key=True), pk=pk, deleted=False)
    require_owner(actor, track)
    require_content(track, "hide")
    affected = list(PlaylistItem.objects.filter(track=track).values_list("playlist_id", flat=True))
    for playlist in (
        Playlist.objects.select_for_update(no_key=True).filter(pk__in=affected).order_by("pk")
    ):
        remove_deleted_track(playlist, track)
    track.deleted = True
    track.save(update_fields=["deleted", "updated_at"])
    # Retain existing cleanup/retention behavior; no audio pipeline changes.
    require_no_hold(track)
    if hasattr(track, "audio"):
        track.audio.delete()


@transaction.atomic
def delete_playlist(user, pk):
    actor = lock_actor(user)
    playlist = get_object_or_404(
        Playlist.objects.select_for_update(no_key=True), pk=pk, deleted=False
    )
    require_owner(actor, playlist)
    require_content(playlist, "hide")
    playlist.deleted = True
    playlist.revision += 1
    playlist.save(update_fields=["deleted", "revision", "updated_at"])
