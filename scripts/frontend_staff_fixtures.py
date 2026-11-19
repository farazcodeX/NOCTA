"""Synthetic moderation fixtures for the disposable browser database."""

import json
import os
import secrets
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.management import call_command
from django.utils import timezone
from django_otp.plugins.otp_totp.models import TOTPDevice

from apps.audio.models import AudioAsset
from apps.catalog.models import Track
from apps.moderation import services
from apps.moderation.models import Case


def seed_staff(path):
    users = get_user_model()
    password = secrets.token_urlsafe(24)
    call_command("setup_moderation_roles", verbosity=0)
    members = {}
    devices = {}

    def user(name, group=None, staff=False):
        member = users.objects.create_user(
            username=f"m11_{name}",
            email=f"{name}@fixtures.example.test",
            password=password,
            is_staff=staff or bool(group),
            verified=True,
        )
        if group:
            member.groups.add(Group.objects.get(name=group))
        if member.is_staff:
            device = TOTPDevice.objects.create(user=member, name="Integration", confirmed=True)
            devices[name] = {
                "id": device.persistent_id,
                "secret": device.key,
                "digits": device.digits,
                "step": device.step,
            }
        members[name] = str(member.pk)
        return member

    owner = user("owner")
    copyright_owner = user("copyright_owner")
    reporter = user("listener")
    suspended = user("suspended")
    issuer = user("issuer", "Senior moderator")
    case_reviewer = user("case", "Senior moderator")
    user("enforcement", "Senior moderator")
    user("copyright", "Copyright reviewer")
    user("appeals", "Senior moderator")
    user("auditor", "Auditor")
    user("moderator", "Moderator")
    user("unassigned", staff=True)
    user("expiry", "Moderator")
    user("revoked", "Moderator")
    limited = user("limited", staff=True)
    limited.user_permissions.add(
        Permission.objects.get(content_type__app_label="moderation", codename="review_copyright")
    )
    appeals_only = user("appeals_only", "Moderator")
    appeals_only.user_permissions.add(
        Permission.objects.get(content_type__app_label="moderation", codename="review_appeals")
    )
    for index in range(6):
        user(f"visual_{index}", "Senior moderator")
        user(f"visual_audit_{index}", "Auditor")

    def track(title, track_owner=owner):
        result = Track.objects.create(
            owner=track_owner,
            title=title,
            status="published",
            visibility="public",
            published_at=timezone.now(),
        )
        AudioAsset.objects.create(
            track=result,
            state="ready",
            duration=1,
            codec="mp3",
            sample_rate=44100,
            original_key="test-only",
            original_bytes=1,
            reserved_bytes=1,
        )
        return result

    track_target = track("North Window")
    enforcement_track = track("Quiet Harbour")
    reported = services.submit_report(
        reporter, {"track": track_target, "reason": "spam", "details": "Repeated promotional text"}
    )
    link_case = Case.objects.create(track=track_target, category="spam")
    case = reported.case
    services.transition(
        case_reviewer,
        case.pk,
        {"revision": case.revision, "note": "Initial triage completed", "assignee": case_reviewer},
    )
    enforcement_case = Case.objects.create(track=enforcement_track, category="spam")
    account_case = Case.objects.create(account=owner, category="abuse")
    overlap_case = Case.objects.create(account=owner, category="harassment")
    suspended_case = Case.objects.create(account=suspended, category="abuse")
    visual_case = Case.objects.create(track=track("Visual case target"), category="other")
    empty_case = Case.objects.create(track=track_target, category="harassment")
    for _ in range(13):
        Case.objects.create(track=track_target, category="abuse")

    def enforce(selected, scope, kind, actor=issuer):
        selected.refresh_from_db()
        return services.enforce(
            actor,
            selected.pk,
            {
                "scope": scope,
                "kind": kind,
                "reason": "Verified fixture decision",
                "revision": selected.revision,
                "confirm": True,
                "expires_at": timezone.now() + timedelta(days=30),
            },
        )

    suspend = enforce(suspended_case, "account", "suspend")
    enforce(overlap_case, "account", "upload")
    enforce(visual_case, "content", "hide")

    def complaint(key):
        rights_track = track(f"Copyright track {key}", copyright_owner)
        return services.submit_copyright(
            reporter,
            {
                "track": rights_track,
                "key": key,
                "contact_email": "claimant@fixtures.example.test",
                "claimant_name": "Casey Listener",
                "rights_holder": "North Studio",
                "work": "Synthetic fixture recording",
                "description": "Test recording credits",
                "signature": "Casey Listener",
                "declarations": {"authority": True, "good_faith": True},
                "evidence_references": ["https://evidence.example.test/work"],
            },
        )

    primary = complaint("review")
    rejected = complaint("reject")
    isolated = complaint("isolated")
    visual_complaint = complaint("visual")
    copyright_appeal = complaint("appeal")
    for state in ("review", "accepted"):
        copyright_appeal.case.refresh_from_db()
        services.decide_copyright(
            issuer,
            copyright_appeal.pk,
            {"revision": copyright_appeal.case.revision, "state": state, "note": "Fixture review"},
        )
    restricted = enforce(copyright_appeal.case, "content", "hide")

    appeals = {}
    for kind, action in {
        "upheld": enforce(
            Case.objects.create(account=owner, category="spam"), "account", "warning"
        ),
        "modified": enforce(
            Case.objects.create(account=owner, category="spam"), "account", "comment"
        ),
        "reversed": enforce(
            Case.objects.create(account=owner, category="spam"), "account", "publish"
        ),
        "visual": enforce(
            Case.objects.create(track=track("Visual review"), category="spam"), "content", "hide"
        ),
        "copyright": restricted,
        "self": enforce(
            Case.objects.create(account=owner, category="spam"),
            "account",
            "interaction",
            actor=case_reviewer,
        ),
    }.items():
        field = (
            "account_action"
            if hasattr(action, "account_id") and action.account_id
            else "content_action"
        )
        item = services.appeal(
            copyright_owner if kind == "copyright" else owner,
            {field: action, "reason": "Please reconsider this recorded action."},
        )
        appeals[kind] = str(item.pk)

    data = {
        "password": password,
        "members": members,
        "devices": devices,
        "case": str(case.pk),
        "report": str(reported.pk),
        "link_case": str(link_case.pk),
        "enforcement_case": str(enforcement_case.pk),
        "enforcement_track": str(enforcement_track.pk),
        "account_case": str(account_case.pk),
        "visual_case": str(visual_case.pk),
        "empty_case": str(empty_case.pk),
        "overlap_case": str(overlap_case.pk),
        "suspension": str(suspend.pk),
        "primary_complaint": str(primary.pk),
        "rejected_complaint": str(rejected.pk),
        "isolated_complaint": str(isolated.pk),
        "visual_complaint": str(visual_complaint.pk),
        "appeals": appeals,
    }
    with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as file:
        json.dump(data, file)
