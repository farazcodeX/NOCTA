"""Idempotent retention and reconciliation; immutable active keys are retained."""

import logging
import time
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.catalog.models import Track
from .models import AudioAsset, MediaVersion, ProcessingJob, StorageGarbage, UploadSession
from .storage import storage
from .uploads import cancel

logger = logging.getLogger("nocta.media.cleanup")


def references():
    retained = set()
    for a, b in AudioAsset.objects.filter(state="ready").values_list(
        "original_key", "playback_key"
    ):
        retained.update([a, b])
    for a, b in MediaVersion.objects.filter(reserved_bytes__gt=0).values_list(
        "original_key", "playback_key"
    ):
        retained.update([a, b])
    for session in UploadSession.objects.filter(reserved_bytes__gt=0):
        retained.update([session.staging_key, session.original_storage_key])
    return retained - {""}


@transaction.atomic
def retire(version_id, cutoff):
    from apps.moderation.models import Evidence

    version = MediaVersion.objects.select_related("track").filter(pk=version_id).first()
    if version is None:
        return False
    owner = (
        get_user_model()
        .objects.select_for_update(no_key=True)
        .filter(pk=version.track.owner_id)
        .first()
    )
    if owner is None:
        return False
    if not Track.objects.select_for_update(no_key=True).filter(pk=version.track_id).exists():
        return False
    version = retirement_candidates(cutoff).select_for_update().filter(pk=version_id).first()
    if version is None or Evidence.objects.filter(version=version).exists():
        return False
    owner.used_bytes -= version.reserved_bytes
    owner.save(update_fields=["used_bytes"])
    for key in (version.original_key, version.playback_key):
        if key:
            StorageGarbage.objects.get_or_create(key=key)
    version.reserved_bytes = 0
    version.state = "expired"
    version.save()
    UploadSession.objects.filter(version=version).update(state="expired", error="retention_expired")
    return True


def retirement_candidates(cutoff):
    return (
        MediaVersion.objects.exclude(active_assets__isnull=False)
        .exclude(state__in=["queued", "processing", "expired", "cancelled"])
        .filter(updated_at__lt=cutoff)
    )


def cleanup(dry_run=False):
    cutoff = timezone.now() - timedelta(seconds=settings.NOCTA_MEDIA_RETENTION)
    counts = {"uploads": 0, "versions": 0, "files": 0, "protected": 0}
    for session in UploadSession.objects.filter(
        state__in=["initialized", "receiving", "uploaded"], expires_at__lt=timezone.now()
    ).select_related("user"):
        counts["uploads"] += 1
        if not dry_run:
            cancel(session.user, session.pk)
            UploadSession.objects.filter(pk=session.pk).update(state="expired")
    for version_id in retirement_candidates(cutoff).values_list("pk", flat=True):
        if dry_run or retire(version_id, cutoff):
            counts["versions"] += 1
    store = storage(create=not dry_run)
    retained = references()
    failed_deletions = 0
    for row in StorageGarbage.objects.all().iterator():
        if row.key in retained:
            counts["protected"] += 1
            continue
        counts["files"] += 1
        if not dry_run:
            try:
                store.delete(row.key)
            except (OSError, ValueError):
                failed_deletions += 1
                continue
            row.delete()
    if failed_deletions:
        logger.warning("media_cleanup_failed", extra={"failed_deletions": failed_deletions})
    # Fresh, uncommitted output cannot meet the retention threshold. Workspaces
    # are additionally protected while any processing job is running.
    for directory in ("originals", "playback", "staging", "work"):
        if directory == "work" and ProcessingJob.objects.filter(state="processing").exists():
            continue
        for path in (store.root / directory).rglob("*"):
            if path.is_symlink() or not path.is_file():
                continue
            key = path.relative_to(store.root).as_posix()
            if (
                key not in retained
                and path.stat().st_mtime < time.time() - settings.NOCTA_MEDIA_RETENTION
            ):
                counts["files"] += 1
                if not dry_run:
                    store.delete(key)
    return counts


def reconcile(repair=False):
    results = {"checked": 0, "mismatched": 0}
    for pk in get_user_model().objects.values_list("pk", flat=True).iterator():
        with transaction.atomic():
            user = get_user_model().objects.select_for_update(no_key=True).get(pk=pk)
            actual = (
                MediaVersion.objects.filter(track__owner=user).aggregate(n=Sum("reserved_bytes"))[
                    "n"
                ]
                or 0
            )
            actual += (
                UploadSession.objects.filter(user=user).aggregate(n=Sum("reserved_bytes"))["n"] or 0
            )
            actual += (
                AudioAsset.objects.filter(track__owner=user)
                .exclude(track_id__in=MediaVersion.objects.values("track_id"))
                .aggregate(n=Sum("reserved_bytes"))["n"]
                or 0
            )
            results["checked"] += 1
            if actual != user.used_bytes:
                results["mismatched"] += 1
                if repair and actual <= user.quota_bytes:
                    user.used_bytes = actual
                    user.save(update_fields=["used_bytes"])
    return results
