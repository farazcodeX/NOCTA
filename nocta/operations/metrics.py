"""Low-cardinality operational snapshots, never a public metrics endpoint."""

import json
import os
import shutil
from datetime import datetime
from pathlib import Path
from django.conf import settings
from django.core.cache import cache
from django.db import connection
from django.db.models import Count, F, Min, Q
from django.utils import timezone
from apps.accounts.email_delivery import delivery_status
from apps.accounts.email_runtime import STALE_AFTER, heartbeat_age as email_heartbeat_age
from apps.audio.models import ProcessingJob, StorageGarbage, UploadSession
from apps.moderation.models import Case, CopyrightComplaint, AccountEnforcement
from apps.moderation.policy import active
from apps.discovery.models import TrackDailyStats


JOB_STATES = ("queued", "processing", "done", "failed", "cancelled")
FAILURE_REASONS = (
    "invalid_media",
    "decoder_terminated",
    "decoder_timeout",
    "processing_failed",
    "superseded",
)


def timestamp_age(now, value):
    try:
        return max(0, (now - datetime.fromisoformat(value)).total_seconds())
    except (ValueError, TypeError):
        return None


def job_status(now):
    queued = Q(state="queued")
    processing = Q(state="processing")
    failed = Q(state="failed")
    due = queued & Q(version_id__isnull=False, available_at__lte=now)
    job_counts = ProcessingJob.objects.aggregate(
        **{state: Count("pk", filter=Q(state=state)) for state in JOB_STATES},
        unknown=Count("pk", filter=~Q(state__in=JOB_STATES)),
        oldest_queued=Min("created_at", filter=queued),
        oldest_processing_update=Min("updated_at", filter=processing),
        expired_leases=Count("pk", filter=processing & Q(lease_until__lt=now)),
        processing_without_lease=Count("pk", filter=processing & Q(lease_until__isnull=True)),
        active_versionless_jobs=Count(
            "pk", filter=(queued | processing) & Q(version_id__isnull=True)
        ),
        due_versioned_jobs=Count("pk", filter=due),
        due_versioned_retries=Count("pk", filter=due & Q(attempts__gt=0)),
        retried_jobs=Count("pk", filter=Q(attempts__gt=1)),
        **{
            f"failed_{reason}": Count("pk", filter=failed & Q(error=reason))
            for reason in FAILURE_REASONS
        },
        failed_other=Count("pk", filter=failed & ~Q(error__in=FAILURE_REASONS)),
    )

    oldest_queued = job_counts["oldest_queued"]
    oldest_processing_update = job_counts["oldest_processing_update"]
    return {
        "jobs": {
            state: job_counts[state] for state in (*JOB_STATES, "unknown") if job_counts[state]
        },
        "queue_oldest_seconds": (
            round(max(0, (now - oldest_queued).total_seconds()), 3) if oldest_queued else 0
        ),
        "processing_oldest_update_age_seconds": (
            round(max(0, (now - oldest_processing_update).total_seconds()), 3)
            if oldest_processing_update
            else None
        ),
        "expired_leases": job_counts["expired_leases"],
        "processing_without_lease": job_counts["processing_without_lease"],
        "active_versionless_jobs": job_counts["active_versionless_jobs"],
        "due_versioned_jobs": job_counts["due_versioned_jobs"],
        "due_versioned_retries": job_counts["due_versioned_retries"],
        "retried_jobs": job_counts["retried_jobs"],
        "failed_job_reasons": {
            reason: job_counts[f"failed_{reason}"] for reason in (*FAILURE_REASONS, "other")
        },
    }


def storage_status():
    root = Path(settings.MEDIA_ROOT)
    try:
        if root.is_dir() and os.access(root, os.R_OK | os.W_OK | os.X_OK):
            disk = shutil.disk_usage(root)
            if disk.total:
                return {
                    "storage_available": True,
                    "storage_free_bytes": disk.free,
                    "storage_free_percent": round(100 * disk.free / disk.total, 2),
                }
    except OSError:
        pass
    return {
        "storage_available": False,
        "storage_free_bytes": None,
        "storage_free_percent": None,
    }


def snapshot():
    now = timezone.now()
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
        cursor.fetchone()
    job_metrics = job_status(now)
    heartbeat_age = timestamp_age(now, cache.get("nocta-media-worker"))
    email = delivery_status()
    email_age = email_heartbeat_age(now)
    email.update(
        worker_live=email_age is not None and email_age < STALE_AFTER,
        heartbeat_age_seconds=email_age,
    )
    from django.contrib.auth import get_user_model

    result = {
        "time": now.isoformat(),
        "database": True,
        "email": email,
        **job_metrics,
        "worker_heartbeat_age_seconds": heartbeat_age,
        **storage_status(),
        "media_cleanup_pending": StorageGarbage.objects.count(),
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
            if isinstance(backup, dict):
                backup_age = timestamp_age(now, backup.get("time"))
                backup_ok = (
                    backup_age is not None
                    and backup.get("ok") is True
                    and backup.get("operation") == "backup"
                )
        except (OSError, ValueError):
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
    if not result["storage_available"]:
        alerts.append("storage_unavailable")
    elif (
        result["storage_free_bytes"] < settings.NOCTA_ALERT_FREE_BYTES
        or result["storage_free_percent"] < settings.NOCTA_ALERT_FREE_PERCENT
    ):
        alerts.append("storage_low")
    if result["queue_oldest_seconds"] > settings.NOCTA_ALERT_QUEUE_SECONDS:
        alerts.append("queue_old")
    if result["expired_leases"]:
        alerts.append("lease_expired")
    if result["processing_without_lease"]:
        alerts.append("processing_lease_missing")
    if result["active_versionless_jobs"]:
        alerts.append("versionless_jobs_active")
    if result["jobs"].get("queued", 0) and (
        heartbeat_age is None or heartbeat_age > settings.NOCTA_ALERT_WORKER_SECONDS
    ):
        alerts.append("worker_stale")
    if result["jobs"].get("failed", 0) >= settings.NOCTA_ALERT_FAILED_JOBS:
        alerts.append("processing_failures")
    if result["moderation_open"] >= settings.NOCTA_ALERT_MODERATION_CASES:
        alerts.append("moderation_backlog")
    if not backup_ok or backup_age is None or backup_age > settings.NOCTA_ALERT_BACKUP_SECONDS:
        alerts.append("backup_unverified")
    result["alerts"] = alerts
    return result
