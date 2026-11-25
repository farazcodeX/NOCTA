"""Transactional social mutations; no external delivery inside database locks."""

from django.contrib.auth import get_user_model
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from apps.catalog.models import Track
from apps.catalog.services import lock_actor
from apps.moderation.policy import require_capability, require_content
from apps.discovery.queries import public_tracks, public_playlists
from .models import Follow, Like, Repost, Comment, Activity, Notification
from .preferences import opted_out


def notify(actor, recipient, kind, track=None, comment=None):
    if actor.pk == recipient.pk or opted_out(kind).filter(user_id=recipient.pk).exists():
        return
    target = str(comment.pk) if comment else str(track.pk) if track else str(recipient.pk)
    key = f"{kind}:{actor.pk}:{recipient.pk}:{target}:{timezone.now().date()}"
    Notification.objects.get_or_create(
        event_key=key,
        defaults={
            "actor": actor,
            "recipient": recipient,
            "kind": kind,
            "track": track,
            "comment": comment,
        },
    )


@transaction.atomic
def follow(actor, username, remove=False):
    User = get_user_model()
    target = User.objects.filter(username=username).first()
    if remove:
        lock_actor(actor)
        Follow.objects.filter(follower=actor, followee__username=username).delete()
        return
    if target is None:
        get_object_or_404(User, username=username)
    locked = {
        u.pk: u
        for u in User.objects.select_for_update(no_key=True)
        .filter(pk__in=[actor.pk, target.pk])
        .order_by("pk")
    }
    if actor.pk not in locked or target.pk not in locked:
        from rest_framework.exceptions import NotFound

        raise NotFound("Account unavailable")
    actor = locked[actor.pk]
    target = locked[target.pk]
    if not actor.is_active:
        raise PermissionDenied("Account inactive")
    require_capability(actor, "interaction")
    require_capability(target, "suspend")
    if not target.is_active or target.private:
        get_object_or_404(User.objects.none())
    if target.pk == actor.pk:
        raise ValidationError("Cannot follow yourself")
    _, created = Follow.objects.get_or_create(follower=actor, followee=target)
    if created:
        notify(actor, target, "follow")


@transaction.atomic
def track_action(actor, pk, kind, remove=False):
    actor = lock_actor(actor)
    model = Like if kind == "like" else Repost
    if remove:
        from apps.moderation.models import Case

        if (
            kind == "repost"
            and Case.objects.filter(repost__user=actor, repost__track_id=pk).exists()
        ):
            raise PermissionDenied("Repost retained for review")
        model.objects.filter(user=actor, track_id=pk).delete()
        Activity.objects.filter(actor=actor, track_id=pk, kind=kind).delete()
        return
    Track.objects.select_for_update(no_key=True).filter(pk=pk).first()
    track = get_object_or_404(public_tracks(), pk=pk)
    _, created = model.objects.get_or_create(user=actor, track=track)
    if created:
        Activity.objects.get_or_create(
            source_key=f"{kind}:{actor.pk}:{pk}",
            defaults={"actor": actor, "track": track, "kind": kind},
        )
        notify(actor, track.owner, kind, track=track)


@transaction.atomic
def create_comment(actor, pk, data, key=None):
    actor = lock_actor(actor)
    Track.objects.select_for_update(no_key=True).filter(pk=pk).first()
    track = get_object_or_404(public_tracks(), pk=pk)
    require_capability(actor, "comment")
    require_content(track, "comments")
    if key:
        previous = Comment.objects.filter(user=actor, idempotency_key=key).first()
        if previous:
            if (
                previous.track_id != track.pk
                or previous.body != data["body"]
                or previous.offset_ms != data.get("offset_ms")
            ):
                from apps.catalog.services import Conflict

                raise Conflict("Idempotency key has a different comment payload")
            return previous
    validate_offset(track, data.get("offset_ms"))
    obj = Comment.objects.create(user=actor, track=track, idempotency_key=key, **data)
    Activity.objects.create(
        actor=actor, track=track, comment=obj, kind="comment", source_key=f"comment:{obj.pk}"
    )
    notify(actor, track.owner, "comment", track=track, comment=obj)
    return obj


def validate_offset(track, offset):
    if offset is None:
        return
    import math

    audio = track.audio
    if (
        audio.state != "ready"
        or audio.duration is None
        or not math.isfinite(audio.duration)
        or audio.duration <= 0
        or offset > math.floor(audio.duration * 1000)
    ):
        raise ValidationError("Offset must lie within a ready, known audio duration")


@transaction.atomic
def edit_comment(actor, pk, data=None):
    actor = lock_actor(actor)
    obj = get_object_or_404(Comment, pk=pk)
    if obj.user_id != actor.pk:
        raise PermissionDenied("Only the comment author may change it")
    from apps.moderation.models import Case

    if Case.objects.filter(comment=obj).exists():
        raise PermissionDenied("Comment retained for review")
    if data is None:
        obj.delete()
        return
    Track.objects.select_for_update(no_key=True).filter(pk=obj.track_id).first()
    track = get_object_or_404(public_tracks(), pk=obj.track_id)
    obj = Comment.objects.select_for_update().get(pk=pk)
    require_capability(actor, "comment")
    require_content(track, "comments")
    validate_offset(track, data.get("offset_ms", obj.offset_ms))
    for name, value in data.items():
        setattr(obj, name, value)
    obj.save()
    return obj


@transaction.atomic
def publication(actor, obj):
    is_track = isinstance(obj, Track)
    eligible = public_tracks() if is_track else public_playlists()
    if actor.private or not eligible.filter(pk=obj.pk).exists():
        return
    kind = "publish_track" if is_track else "publish_playlist"
    target = {"track": obj} if is_track else {"playlist": obj}
    activity, created = Activity.objects.get_or_create(
        source_key=f"{kind}:{obj.pk}", defaults={"actor": actor, "kind": kind, **target}
    )
    if not created:
        return
    recipients = (
        Follow.objects.filter(followee=actor, follower__is_active=True)
        .exclude(follower_id__in=opted_out(kind))
        .values_list("follower_id", flat=True)
    )
    batch = []
    for recipient in recipients.iterator(chunk_size=500):
        batch.append(
            Notification(
                actor=actor,
                recipient_id=recipient,
                kind=kind,
                event_key=f"publication:{activity.pk}:{recipient}",
                **target,
            )
        )
        if len(batch) == 500:
            Notification.objects.bulk_create(batch, ignore_conflicts=True)
            batch = []
    if batch:
        Notification.objects.bulk_create(batch, ignore_conflicts=True)
