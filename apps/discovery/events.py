"""Qualified attempts: account/day caps, elapsed server time and actual stream handoff."""

from datetime import timedelta
import math
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import F
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from apps.accounts.sessions import valid_session
from apps.catalog.models import Track
from .models import PlaybackSession, PlayCredit, TrackDailyStats
from .queries import public_tracks


@transaction.atomic
def start(user, token, track_id):
    get_user_model().objects.select_for_update(no_key=True).get(pk=user.pk)
    auth = valid_session(token or {}, user, lock=True)
    track = get_object_or_404(public_tracks(), pk=track_id)
    if (
        PlaybackSession.objects.filter(
            user=user, created_at__gte=timezone.now() - timedelta(hours=1)
        ).count()
        >= settings.NOCTA_PLAYBACK_START_LIMIT
    ):
        raise ValidationError("Playback-session budget reached")
    if not track.audio.duration or track.audio.duration <= 0:
        raise ValidationError("Duration unavailable")
    return PlaybackSession.objects.create(
        user=user,
        auth_session=auth,
        track=track,
        version_id=track.audio.active_version_id,
        duration=track.audio.duration,
        expires_at=timezone.now() + timedelta(hours=2),
    )


def delivered(request, asset):
    identifier = request.query_params.get("playback_session")
    if not identifier or request.method != "GET":
        return
    import uuid

    try:
        identifier = uuid.UUID(identifier)
    except ValueError:
        raise ValidationError("Invalid playback session") from None
    if not request.user.is_authenticated:
        raise ValidationError("A live authentication session is required")
    auth = valid_session(request.auth or {}, request.user)
    session = get_object_or_404(
        PlaybackSession,
        pk=identifier,
        user=request.user,
        auth_session=auth,
        track=asset.track_id,
        version_id=asset.active_version_id,
        for_history=False,
        expires_at__gt=timezone.now(),
    )
    PlaybackSession.objects.filter(pk=session.pk, delivered_at__isnull=True).update(
        delivered_at=timezone.now()
    )


@transaction.atomic
def complete(user, token, identifier, seconds):
    get_user_model().objects.select_for_update(no_key=True).get(pk=user.pk)
    auth = valid_session(token or {}, user, lock=True)
    session = get_object_or_404(
        PlaybackSession, pk=identifier, user=user, auth_session=auth, for_history=False
    )
    Track.objects.select_for_update(no_key=True).get(pk=session.track_id)
    session = PlaybackSession.objects.select_for_update().get(pk=session.pk)
    get_object_or_404(public_tracks(), pk=session.track_id)
    if session.completed:
        return False
    now = timezone.now()
    threshold = min(30.0, max(0.1, session.duration / 2))
    if (
        not math.isfinite(seconds)
        or session.expires_at <= now
        or session.delivered_at is None
        or (now - session.delivered_at).total_seconds() < threshold
        or seconds < threshold
        or seconds > session.duration + 2
        or seconds > (now - session.delivered_at).total_seconds() + 2
    ):
        raise ValidationError("Playback is expired, too short or inconsistent")
    day = now.date()
    if PlayCredit.objects.filter(user=user, day=day).count() >= settings.NOCTA_PLAYBACK_DAILY_LIMIT:
        raise ValidationError("Daily playback budget reached")
    _, created = PlayCredit.objects.get_or_create(user=user, track=session.track, day=day)
    if created:
        stat, _ = TrackDailyStats.objects.get_or_create(track=session.track, day=day)
        TrackDailyStats.objects.filter(pk=stat.pk).update(plays=F("plays") + 1)
    session.completed = True
    session.save(update_fields=["completed", "updated_at"])
    return created
