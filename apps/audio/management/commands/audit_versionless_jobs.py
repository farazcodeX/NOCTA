"""Read-only inventory of processing jobs with no media version."""

import json
from collections import Counter
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.core.serializers.json import DjangoJSONEncoder
from django.db import DatabaseError, connection, transaction
from django.db.models import Case, Count, Exists, F, Min, OuterRef, Q, Value, When
from django.utils import timezone

from apps.audio.models import MediaVersion, ProcessingJob, UploadSession

KNOWN_STATES = ("queued", "processing", "done", "failed", "cancelled")
GROUP_FIELDS = (
    "job_state",
    "asset_present",
    "track_established",
    "session_context",
    "association_ambiguous",
    "lease_condition",
    "lease_token_present",
    "availability",
    "age_bucket",
    "queue_age_threshold_exceeded",
)
MAX_DETAILS = 1000


def classified_jobs(now, queue_threshold):
    track_id = OuterRef("asset__track_id")
    active_version_id = OuterRef("asset__active_version_id")
    owner_id = OuterRef("asset__track__owner_id")
    versions = MediaVersion.objects.filter(track_id=track_id)
    sessions = UploadSession.objects.filter(track_id=track_id)
    active_sessions = UploadSession.objects.filter(version_id=active_version_id)
    active_version_present = Q(asset__active_version_id__isnull=False)
    active_on_track = Q(asset__active_version__track_id=F("asset__track_id"))
    valid_active_session = Exists(active_sessions.filter(track_id=track_id, user_id=owner_id))
    inconsistent_session = Exists(active_sessions.exclude(track_id=track_id, user_id=owner_id))
    version_has_job = Exists(ProcessingJob.objects.filter(version_id=active_version_id))
    inconsistent_track_session = Exists(
        sessions.filter(
            ~Q(user_id=owner_id) | (Q(version_id__isnull=False) & ~Q(version__track_id=track_id))
        )
    )

    return ProcessingJob.objects.filter(version_id__isnull=True).annotate(
        job_state=Case(When(state__in=KNOWN_STATES, then=F("state")), default=Value("unknown")),
        asset_present=Q(asset_id__isnull=False),
        track_established=Q(asset__track_id__isnull=False),
        session_context=Case(
            When(active_on_track & valid_active_session, then=Value("asset_active_version")),
            When(Exists(sessions), then=Value("track_only")),
            default=Value("unavailable"),
        ),
        asset_active_version_present=active_version_present,
        asset_active_version_on_track=Case(
            When(active_on_track, then=Value(True)), default=Value(False)
        ),
        active_version_has_job=version_has_job,
        track_has_versions=Exists(versions),
        association_ambiguous=(
            Q(Exists(versions[1:]))
            | Q(Exists(sessions[1:]))
            | (active_version_present & ~active_on_track)
            | Q(inconsistent_session)
            | Q(inconsistent_track_session)
            | Q(version_has_job)
        ),
        lease_token_present=Q(lease_token__isnull=False),
        lease_condition=Case(
            When(lease_until__isnull=True, then=Value("missing")),
            When(lease_until__lt=now, then=Value("expired")),
            default=Value("unexpired"),
        ),
        availability=Case(
            When(available_at__lte=now, then=Value("due")),
            default=Value("future"),
        ),
        age_bucket=Case(
            When(created_at__isnull=True, then=Value("unknown")),
            When(created_at__gt=now, then=Value("future")),
            When(created_at__gt=now - timedelta(minutes=5), then=Value("under_5_minutes")),
            When(created_at__gt=now - timedelta(minutes=30), then=Value("5_to_30_minutes")),
            When(created_at__gt=now - timedelta(hours=2), then=Value("30_minutes_to_2_hours")),
            When(created_at__gt=now - timedelta(days=1), then=Value("2_to_24_hours")),
            When(created_at__gte=now - timedelta(days=7), then=Value("1_to_7_days")),
            default=Value("over_7_days"),
        ),
        queue_age_threshold_exceeded=Q(
            state="queued", created_at__lt=now - timedelta(seconds=queue_threshold)
        ),
    )


def assess(row):
    state = row["job_state"]
    lease = row["lease_condition"]
    risks = []
    if state == "queued":
        risks.append("ACTIVE_QUEUE_RISK")
    elif state == "processing":
        risks.append("SCRATCH_RETENTION_REVIEW")
        if lease != "unexpired" or not row["lease_token_present"]:
            risks.append("STALE_LEASE_REVIEW")
    elif state in ("done", "failed", "cancelled"):
        risks.append("HISTORICAL_RECORD_REVIEW")
    if row["association_ambiguous"]:
        risks.append("RELATIONSHIP_AMBIGUITY")
    if (
        state == "unknown"
        or row["age_bucket"] in ("future", "unknown")
        or (state in ("queued", "processing") and not row["track_established"])
    ):
        risks.append("UNKNOWN_REQUIRES_INVESTIGATION")
    if state in ("done", "cancelled") and risks == ["HISTORICAL_RECORD_REVIEW"]:
        risks.append("NO_IMMEDIATE_OPERATIONAL_RISK")
    return risks


def seconds_between(later, earlier):
    if later is None or earlier is None:
        return None
    return round((later - earlier).total_seconds(), 3)


def otherwise_due(row):
    # The worker applies these time predicates, then requires a non-null version.
    return (row["job_state"] == "queued" and row["availability"] == "due") or (
        row["job_state"] == "processing" and row["lease_condition"] == "expired"
    )


def summarize(groups, now):
    counts = {field: Counter() for field in GROUP_FIELDS}
    risk_counts = Counter()
    operational = Counter()
    oldest_queued = None
    for row in groups:
        number = row["count"]
        for field in GROUP_FIELDS:
            value = row[field]
            label = ("yes" if value else "no") if isinstance(value, bool) else value
            counts[field][label] += number
        for risk in assess(row):
            risk_counts[risk] += number
        operational["versionless_jobs"] += number
        if otherwise_due(row):
            operational["otherwise_due_but_excluded"] += number
        if row["job_state"] == "queued":
            operational["queued"] += number
            if row["queue_age_threshold_exceeded"]:
                operational["queued_over_alert_age"] += number
            created_at = row["oldest"]
            if created_at is not None and (oldest_queued is None or created_at < oldest_queued):
                oldest_queued = created_at
        elif row["job_state"] == "processing":
            operational["processing_scratch_guard"] += number
            if row["lease_condition"] == "expired":
                operational["expired_leases"] += number
            elif row["lease_condition"] == "missing":
                operational["missing_processing_leases"] += number
            if not row["lease_token_present"]:
                operational["missing_processing_lease_tokens"] += number
    summary = {
        key: operational[key]
        for key in (
            "versionless_jobs",
            "otherwise_due_but_excluded",
            "queued",
            "queued_over_alert_age",
            "processing_scratch_guard",
            "expired_leases",
            "missing_processing_leases",
            "missing_processing_lease_tokens",
        )
    }
    age = seconds_between(now, oldest_queued)
    summary["oldest_versionless_queued_age_seconds"] = max(0, age) if age is not None else None
    summary["claim_eligible"] = 0
    summary["direct_job_session_links"] = 0
    return counts, risk_counts, summary


def details(jobs, limit, now):
    rows = jobs.order_by("created_at", "pk").values(
        "id",
        "asset_id",
        "asset__track_id",
        "created_at",
        "available_at",
        "lease_until",
        "asset_active_version_present",
        "asset_active_version_on_track",
        "active_version_has_job",
        "track_has_versions",
        *GROUP_FIELDS,
    )[:limit]
    result = []
    for row in rows:
        row["track_id"] = row.pop("asset__track_id")
        row["version_present"] = False
        row["direct_upload_session_present"] = False
        row["claim_eligible"] = False
        row["otherwise_due"] = otherwise_due(row)
        row["age_seconds"] = seconds_between(now, row["created_at"])
        row["lease_remaining_seconds"] = seconds_between(row["lease_until"], now)
        row["risk_classifications"] = assess(row)
        result.append(row)
    return result


def inventory(limit):
    if (
        connection.vendor != "postgresql"
        or connection.in_atomic_block
        or not connection.get_autocommit()
    ):
        raise CommandError(
            "Inventory requires PostgreSQL and a fresh autocommit transaction context."
        )

    with transaction.atomic():
        # Establish one stable, read-only snapshot before any inventory query.
        with connection.cursor() as cursor:
            cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        now = timezone.now()
        threshold = settings.NOCTA_ALERT_QUEUE_SECONDS
        jobs = classified_jobs(now, threshold)
        total = ProcessingJob.objects.count()
        groups = (
            jobs.order_by()
            .values(*GROUP_FIELDS)
            .annotate(count=Count("pk"), oldest=Min("created_at"))
        )
        counts, risks, summary = summarize(groups, now)
        records = details(jobs, limit, now)

    versionless = summary["versionless_jobs"]
    return {
        "as_of": now,
        "total_jobs": total,
        "versionless_jobs": versionless,
        "versionless_percentage": round(100 * versionless / total, 4) if total else 0,
        "queue_alert_threshold_seconds": threshold,
        "counts": counts,
        "risk_counts": risks,
        "operational_summary": summary,
        "detail_limit": limit,
        "detail_count": len(records),
        "details_truncated": len(records) < versionless,
        "records": records,
    }


class Command(BaseCommand):
    help = "Inventory versionless processing jobs in a read-only PostgreSQL snapshot."

    def add_arguments(self, parser):
        parser.add_argument("--format", choices=("text", "json"), default="text")
        parser.add_argument(
            "--limit", type=int, default=50, help="Maximum detail rows, from 0 to 1000."
        )

    def handle(self, *args, **options):
        limit = options["limit"]
        if not 0 <= limit <= MAX_DETAILS:
            raise CommandError(f"--limit must be between 0 and {MAX_DETAILS}.")
        try:
            result = inventory(limit)
        except DatabaseError:
            raise CommandError(
                "Read-only job inventory failed. No results were produced."
            ) from None
        if options["format"] == "json":
            self.stdout.write(json.dumps(result, cls=DjangoJSONEncoder, sort_keys=True))
            return
        self.stdout.write(
            f"Versionless jobs: {result['versionless_jobs']} of {result['total_jobs']}"
        )
        self.stdout.write(f"Versionless percentage: {result['versionless_percentage']}%")
        self.stdout.write(f"Snapshot: {result['as_of'].isoformat()}")
        for field, counts in result["counts"].items():
            grouped = ", ".join(f"{name}={count}" for name, count in sorted(counts.items()))
            self.stdout.write(f"{field}: {grouped or 'none'}")
        self.stdout.write(f"Risk counts: {json.dumps(result['risk_counts'], sort_keys=True)}")
        self.stdout.write(
            f"Operational summary: {json.dumps(result['operational_summary'], sort_keys=True)}"
        )
        self.stdout.write(
            f"Detail rows: {result['detail_count']} of {result['versionless_jobs']}"
            f" (truncated: {'yes' if result['details_truncated'] else 'no'})"
        )
        for row in result["records"]:
            self.stdout.write(json.dumps(row, cls=DjangoJSONEncoder, sort_keys=True))
