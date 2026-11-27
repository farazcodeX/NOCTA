"""Low-cardinality operational snapshots, never a public metrics endpoint."""

import json
import shutil
from datetime import datetime
from pathlib import Path
from django.conf import settings
from django.core.cache import cache
from django.db import connection
from django.db.models import Count, Min, F
from django.utils import timezone
from apps.accounts.email_delivery import delivery_status
from apps.accounts.email_runtime import STALE_AFTER, heartbeat_age as email_heartbeat_age
from apps.audio.models import ProcessingJob, UploadSession
from apps.moderation.models import Case, CopyrightComplaint, AccountEnforcement
from apps.moderation.policy import active
from apps.discovery.models import TrackDailyStats


def snapshot():
    now = timezone.now()
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
        cursor.fetchone()
    jobs = ProcessingJob.objects.all()
    counts = {
        row["state"]: row["count"] for row in jobs.values("state").annotate(count=Count("pk"))
    }
    first = jobs.filter(state="queued").aggregate(first=Min("created_at"))["first"]
    queue_age = max(0, (now - first).total_seconds()) if first else 0
    stale = jobs.filter(state="processing", lease_until__lt=now).count()
    heartbeat = cache.get("nocta-media-worker")
    try:
        heartbeat_age = (
            (now - datetime.fromisoformat(heartbeat)).total_seconds() if heartbeat else None
        )
    except (ValueError, TypeError):
        heartbeat_age = None
    email = delivery_status()
    email_age = email_heartbeat_age(now)
    email.update(
        worker_live=email_age is not None and email_age < STALE_AFTER,
        heartbeat_age_seconds=email_age,
    )
    disk = shutil.disk_usage(settings.MEDIA_ROOT)
    from django.contrib.auth import get_user_model

    result = {
        "time": now.isoformat(),
        "database": True,
        "email": email,
        "jobs": counts,
        "queue_oldest_seconds": round(queue_age, 3),
        "expired_leases": stale,
        "worker_heartbeat_age_seconds": heartbeat_age,
        "storage_free_bytes": disk.free,
        "storage_free_percent": round(100 * disk.free / disk.total, 2),
        "uploads": UploadSession.objects.count(),
        "moderation_open": Case.objects.exclude(state__in=["resolved", "dismissed"]).count(),
        "copyright_pending": CopyrightComplaint.objects.filter(
            state__in=["submitted", "review", "information"]
        ).count(),
        "active_account_actions": active(AccountEnforcement.objects.all()).count(),
        "quota_exhausted_accounts": get_user_model()
        .objects.filter(used_bytes__gte=F("quota_bytes"))
        .count(),
        "play_statistics_days": TrackDailyStats.objects.count(),
    }
    status = settings.NOCTA_BACKUP_STATUS_FILE
    backup_age = None
    backup_ok = False
    if status:
        try:
            backup = json.loads(Path(status).read_text())
            backup_ok = backup.get("ok") is True and backup.get("operation") == "backup"
            backup_age = (now - datetime.fromisoformat(backup["time"])).total_seconds()
        except (OSError, ValueError, KeyError, TypeError):
            pass
    result.update(backup_ok=backup_ok, backup_age_seconds=backup_age)
    alerts = []
    if email["due"]:
        if not email["worker_live"]:
            alerts.append("email_worker_stale")
        if email["oldest_due_seconds"] >= STALE_AFTER:
            alerts.append("email_queue_old")
    if email["expired_leases"]:
        alerts.append("email_lease_expired")
    if email["recent_uncertain"]:
        alerts.append("email_handoff_uncertain")
    if email["recent_failed"]:
        alerts.append("email_delivery_failed")
    if (
        disk.free < settings.NOCTA_ALERT_FREE_BYTES
        or result["storage_free_percent"] < settings.NOCTA_ALERT_FREE_PERCENT
    ):
        alerts.append("storage_low")
    if queue_age > settings.NOCTA_ALERT_QUEUE_SECONDS:
        alerts.append("queue_old")
    if stale:
        alerts.append("lease_expired")
    if counts.get("queued", 0) and (
        heartbeat_age is None or heartbeat_age > settings.NOCTA_ALERT_WORKER_SECONDS
    ):
        alerts.append("worker_stale")
    if counts.get("failed", 0) >= settings.NOCTA_ALERT_FAILED_JOBS:
        alerts.append("processing_failures")
    if result["moderation_open"] >= settings.NOCTA_ALERT_MODERATION_CASES:
        alerts.append("moderation_backlog")
    if not backup_ok or backup_age is None or backup_age > settings.NOCTA_ALERT_BACKUP_SECONDS:
        alerts.append("backup_unverified")
    result["alerts"] = alerts
    return result
