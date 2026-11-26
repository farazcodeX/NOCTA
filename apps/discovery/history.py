"""Private recency updates, separate from qualified chart credits."""

import logging
import math
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import DatabaseError, transaction
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import generics, permissions, serializers
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from apps.accounts.sessions import valid_session
from apps.catalog.serializers import TrackSerializer
from apps.social.summary import prime_tracks
from .models import PlaybackSession, RecentlyPlayed
from .queries import public_tracks

logger = logging.getLogger(__name__)
HISTORY_LIMIT = 200
ORDER = ("-last_played_at", "track_id")


def lock_listener(user):
    return get_user_model().objects.select_for_update(no_key=True).get(pk=user.pk)


def start_history(user, token, asset):
    """An optional ticket side effect. Failures leave the ticket usable."""
    if not asset.duration or not math.isfinite(asset.duration) or asset.duration <= 0:
        return None
    try:
        with transaction.atomic():
            user = lock_listener(user)
            auth = valid_session(token, user, lock=True)
            now = timezone.now()
            if not public_tracks().filter(pk=asset.track_id).exists():
                return None
            if (
                PlaybackSession.objects.filter(
                    user=user, for_history=True, created_at__gte=now - timedelta(hours=1)
                ).count()
                >= settings.NOCTA_PLAYBACK_START_LIMIT
            ):
                return None
            return PlaybackSession.objects.create(
                user=user,
                auth_session=auth,
                track_id=asset.track_id,
                version_id=asset.active_version_id,
                duration=asset.duration,
                expires_at=now + timedelta(hours=2),
                for_history=True,
            )
    except DatabaseError:
        logger.warning("Could not register a listening history attempt")
        return None


def mark_history_delivery(request, asset):
    """Called only after normal stream authorization, file and range checks."""
    token = request.auth
    if request.method != "GET" or not isinstance(token, dict) or not token.get("history"):
        return
    now = timezone.now()
    try:
        with transaction.atomic():
            PlaybackSession.objects.filter(
                pk=token["history"],
                user=request.user,
                auth_session_id=token["sid"],
                track_id=asset.track_id,
                version_id=asset.active_version_id,
                expires_at__gt=now,
                delivered_at__isnull=True,
                for_history=True,
            ).update(delivered_at=now)
    except DatabaseError:
        logger.warning("Could not register a listening history delivery")


class HistoryEntries(serializers.ListSerializer):
    def to_representation(self, data):
        rows = [row for row in data if row.track is not None]
        prime_tracks([row.track for row in rows], self.context)
        return super().to_representation(rows)


class HistoryEntry(serializers.ModelSerializer):
    track = TrackSerializer(read_only=True)

    class Meta:
        model = RecentlyPlayed
        list_serializer_class = HistoryEntries
        fields = ["track", "last_played_at"]


class HistoryProgress(serializers.Serializer):
    seconds = serializers.FloatField(min_value=0, max_value=3600)


class PrivateHistory(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "playback_event"
    filter_backends = []

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        return response


class HistoryList(PrivateHistory, generics.ListAPIView):
    serializer_class = HistoryEntry

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return RecentlyPlayed.objects.none()
        tracks = public_tracks()
        return (
            RecentlyPlayed.objects.filter(user=self.request.user, track__in=tracks)
            .prefetch_related(Prefetch("track", queryset=tracks))
            .order_by(*ORDER)
        )

    @extend_schema(operation_id="me_recently_played_clear", responses={204: None})
    def delete(self, request):
        return remove_history(request)


class HistoryItem(PrivateHistory):
    @extend_schema(request=None, responses={204: None})
    def delete(self, request, pk):
        return remove_history(request, pk)


@transaction.atomic
def remove_history(request, track=None):
    user = lock_listener(request.user)
    valid_session(request.auth or {}, user, lock=True)
    items = RecentlyPlayed.objects.filter(user=user)
    attempts = PlaybackSession.objects.filter(user=user, for_history=True)
    if track is not None:
        items = items.filter(track_id=track)
        attempts = attempts.filter(track_id=track)
    # Serialize against completion in either order. An in-flight attempt cannot
    # recreate an entry after it has been removed or after the account clears.
    attempts.delete()
    items.delete()
    return Response(status=204)


class HistoryComplete(PrivateHistory):
    serializer_class = HistoryProgress

    @extend_schema(responses={204: None})
    @transaction.atomic
    def post(self, request, pk):
        payload = self.get_serializer(data=request.data)
        payload.is_valid(raise_exception=True)
        user = lock_listener(request.user)
        auth = valid_session(request.auth or {}, user, lock=True)
        attempt = get_object_or_404(
            PlaybackSession.objects.select_for_update(),
            pk=pk,
            user=user,
            auth_session=auth,
            for_history=True,
            expires_at__gt=timezone.now(),
        )
        if attempt.completed:
            return Response(status=204)
        track = get_object_or_404(
            public_tracks().select_for_update(of=("self",)),
            pk=attempt.track_id,
            audio__active_version_id=attempt.version_id,
        )
        now = timezone.now()
        seconds = payload.validated_data["seconds"]
        threshold = min(5, attempt.duration / 2)
        elapsed = (now - attempt.delivered_at).total_seconds() if attempt.delivered_at else 0
        if (
            not math.isfinite(seconds)
            or seconds < threshold
            or elapsed < threshold
            or seconds > min(attempt.duration, elapsed) + 0.5
        ):
            raise ValidationError("Playback has not qualified")
        RecentlyPlayed.objects.update_or_create(
            user=user, track=track, defaults={"last_played_at": now}
        )
        surplus = RecentlyPlayed.objects.filter(user=user).order_by(*ORDER)
        RecentlyPlayed.objects.filter(pk__in=surplus.values("pk")[HISTORY_LIMIT:]).delete()
        attempt.completed = True
        attempt.save(update_fields=["completed", "updated_at"])
        return Response(status=204)
