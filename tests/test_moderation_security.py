"""PostgreSQL moderation, live-policy, audit and privileged-authentication regressions."""

from apps.moderation.models import ContentRestriction, AccountEnforcement
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import uuid
import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.cache import cache
from django.db import transaction, DatabaseError, close_old_connections
from django.utils import timezone
from django_otp.oath import totp
from django_otp.plugins.otp_totp.models import TOTPDevice
from rest_framework.test import APIClient
from rest_framework.exceptions import APIException
from apps.accounts.sessions import issue_session, valid_session, rotate_session
from apps.catalog.models import Track, Playlist
from apps.catalog.policy import tracks_for, playlists_for
from apps.audio.models import AudioAsset
from apps.discovery.queries import public_tracks
from apps.moderation import services
from apps.moderation.models import Report, Case, CopyrightComplaint, AuditEvent, Evidence
from apps.moderation.policy import require_capability
from tests.moderation_helpers import PASSWORD, authenticate_staff

pytestmark = pytest.mark.django_db


@pytest.fixture
def world():
    cache.clear()
    User = get_user_model()
    owner = User.objects.create_user(
        username="mod-owner", email="owner@mod.test", password=PASSWORD, verified=True
    )
    reporter = User.objects.create_user(
        username="mod-reporter", email="reporter@mod.test", password=PASSWORD, verified=True
    )
    staff = User.objects.create_user(username="mod-staff", email="staff@mod.test", is_staff=True)
    staff.user_permissions.set(Permission.objects.filter(content_type__app_label="moderation"))
    track = Track.objects.create(
        owner=owner, title="Synthetic evidence", status="published", visibility="public"
    )
    AudioAsset.objects.create(
        track=track,
        state="ready",
        duration=1,
        codec="mp3",
        sample_rate=44100,
        original_bytes=0,
        reserved_bytes=0,
    )
    return owner, reporter, staff, track


def client(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


def report_case(world, target="track"):
    owner, reporter, staff, track = world
    return services.submit_report(
        reporter,
        {
            target: track if target == "track" else owner,
            "reason": "abuse",
            "details": "Needs review",
        },
    ).case


def enforce(world, kind="quarantine", scope="content", expires_at=None):
    case = report_case(world, "account" if scope == "account" else "track")
    action = services.enforce(
        world[2],
        case.pk,
        {
            "revision": 0,
            "scope": scope,
            "kind": kind,
            "reason": "Reviewed",
            "confirm": True,
            "expires_at": expires_at,
        },
    )
    return case, action


def test_report_idempotency_privacy_and_withdraw(world):
    owner, reporter, staff, track = world
    c = client(reporter)
    data = {"track": str(track.pk), "reason": "spam", "details": "Repeated spam"}
    a = c.post("/api/v1/reports/", data)
    b = c.post("/api/v1/reports/", data)
    assert a.status_code == b.status_code == 201 and a.data["id"] == b.data["id"]
    assert Report.objects.count() == Case.objects.count() == 1
    for other in [owner, staff]:
        c.force_authenticate(other)
        assert c.get("/api/v1/reports/" + a.data["id"] + "/").status_code == 404
    c.force_authenticate(reporter)
    assert c.post("/api/v1/reports/" + a.data["id"] + "/withdraw/").status_code == 200
    assert AuditEvent.objects.filter(event="report.withdrawn").count() == 1
    assert "reporter" not in a.data and "case" not in a.data


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"track": str(uuid.uuid4())},
        {"account": str(uuid.uuid4())},
        {"reason": "unsupported"},
        {"details": ""},
        {"track": "bad-id"},
        {"comment": str(uuid.uuid4())},
        {"repost": str(uuid.uuid4())},
    ],
)
def test_invalid_reports(world, payload):
    data = {"track": str(world[3].pk), "reason": "spam", "details": "Issue"}
    if not payload:
        data.pop("track")
    data.update(payload)
    assert client(world[1]).post("/api/v1/reports/", data).status_code == 400
    assert Report.objects.count() == 0


def test_report_budget(world, settings, monkeypatch):
    monkeypatch.setitem(settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"], "moderation", "1/hour")
    cache.clear()
    c = client(world[1])
    data = {"track": str(world[3].pk), "reason": "spam", "details": "Issue"}
    assert c.post("/api/v1/reports/", data).status_code == 201
    assert c.post("/api/v1/reports/", data).status_code == 429


def test_case_revision_transitions_assignments(world):
    case = report_case(world)
    staff = world[2]
    case = services.transition(
        staff,
        case.pk,
        {"revision": 0, "state": "investigating", "assignee": staff, "note": "Investigation"},
    )
    assert case.revision == 1 and case.assignee == staff
    with pytest.raises(APIException):
        services.transition(staff, case.pk, {"revision": 0, "state": "resolved", "note": "stale"})
    with pytest.raises(APIException):
        services.transition(staff, case.pk, {"revision": 1, "state": "resolved"})
    case = services.transition(
        staff, case.pk, {"revision": 1, "state": "resolved", "note": "Reviewed"}
    )
    case = services.transition(
        staff, case.pk, {"revision": 2, "state": "investigating", "note": "New evidence"}
    )
    assert case.revision == 3
    assert AuditEvent.objects.filter(case=case, event="case.changed").count() == 3


@pytest.mark.parametrize(
    "permission",
    [
        "review_cases",
        "enforce_content",
        "enforce_accounts",
        "review_copyright",
        "read_audit",
        "review_appeals",
    ],
)
def test_staff_flag_alone_never_grants_permission(world, permission):
    staff = world[2]
    staff.user_permissions.clear()
    with pytest.raises(APIException):
        services.authorize(staff, permission)


def test_staff_mfa_enrollment_replay_and_session_binding(world, tmp_path):
    staff = world[2]
    staff.set_password(PASSWORD)
    staff.save()
    token = issue_session(staff)
    c = client(staff)
    c.force_authenticate(staff, token.access_token)
    denied = c.get("/api/v1/staff/cases/")
    assert denied.status_code == 403
    assert denied.data["error"]["code"] == "staff_mfa_required"
    response = c.post("/api/v1/staff/mfa/", {"password": PASSWORD})
    assert response.status_code == 403 and "configuration_url" not in response.data
    from django.core.management import call_command

    admin = get_user_model().objects.create_superuser(
        username="enrollment-admin", email="enrollment-admin@mod.test", password=PASSWORD
    )
    output = tmp_path / "totp-provisioning.txt"
    call_command(
        "enroll_staff_mfa",
        actor=admin.username,
        target=staff.username,
        output=str(output),
        reason="Verified staff identity",
        confirm=True,
    )
    assert output.stat().st_mode & 0o077 == 0
    assert output.read_text().startswith("otpauth://")
    device = TOTPDevice.objects.get(user=staff)
    data = {
        "password": PASSWORD,
        "device": device.persistent_id,
        "token": str(totp(device.bin_key)),
    }
    verified = c.post("/api/v1/staff/mfa/", data)
    assert verified.status_code == 200
    assert verified["Cache-Control"] == "private, no-store"
    assert set(verified.data) == {"detail", "expires_in", "capabilities"}
    assert 30 <= verified.data["expires_in"] <= 600
    assert "review_cases" in verified.data["capabilities"]
    assert c.get("/api/v1/staff/cases/").status_code == 200
    assert c.post("/api/v1/staff/mfa/", data).status_code == 403
    c.force_authenticate(staff, issue_session(staff).access_token)
    assert c.get("/api/v1/staff/cases/").status_code == 403
    assert AuditEvent.objects.filter(event="mfa.failed").exists()


@pytest.mark.parametrize("kind", ["hide", "quarantine"])
def test_content_enforcement_live_shared_policy(world, kind):
    owner, reporter, staff, track = world
    c = client(owner)
    assert tracks_for(owner).filter(pk=track.pk).exists()
    case, restriction = enforce(world, kind)
    assert not tracks_for(owner).filter(pk=track.pk).exists()
    assert not public_tracks().filter(pk=track.pk).exists()
    paths = [
        f"tracks/{track.pk}/",
        f"tracks/{track.pk}/stream/",
        f"tracks/{track.pk}/waveform/",
        f"tracks/{track.pk}/share/",
        f"tracks/{track.pk}/comments/",
    ]
    for path in paths:
        assert c.get("/api/v1/" + path).status_code == 404
    assert c.post(f"/api/v1/tracks/{track.pk}/playback-ticket/").status_code == 404
    track.refresh_from_db()
    assert track.visibility == "public" and track.status == "published" and not track.taken_down
    assert Evidence.objects.filter(case=case).exists()
    services.restore(
        staff,
        case.pk,
        {
            "revision": 1,
            "scope": "content",
            "action": restriction.pk,
            "confirm": True,
            "reason": "Restored",
        },
    )
    assert public_tracks().filter(pk=track.pk).exists()


@pytest.mark.parametrize("kind", ["upload", "publish", "comment", "interaction", "suspend"])
def test_account_restrictions_and_overlaps(world, kind):
    owner = world[0]
    _, action = enforce(world, kind, "account")
    with pytest.raises(APIException):
        require_capability(owner, kind)
    action.expires_at = timezone.now() - timedelta(seconds=1)
    action.save()
    require_capability(owner, kind)
    assert services.expire() == 1
    assert AuditEvent.objects.filter(event="action.expired").exists()


def test_suspension_revokes_existing_tokens_and_review_only_access(world):
    owner = world[0]
    token = issue_session(owner)
    _, action = enforce(world, "suspend", "account")
    owner.refresh_from_db()
    with pytest.raises(APIException):
        valid_session(token.access_token, owner)
    with pytest.raises(APIException):
        issue_session(owner)
    with pytest.raises(APIException):
        rotate_session(str(token))
    c = APIClient()
    r = c.post("/api/v1/review-access/", {"username": owner.username, "password": PASSWORD})
    assert r.status_code == 200, r.data
    c.credentials(HTTP_AUTHORIZATION="Bearer " + r.data["access"])
    assert c.get("/api/v1/me/restrictions/").status_code == 200
    assert (
        c.post(
            "/api/v1/appeals/", {"account_action": str(action.pk), "reason": "Please review"}
        ).status_code
        == 201
    )
    assert c.get("/api/v1/me/").status_code == 401


def test_copyright_is_separate_and_needs_accepted_decision(world):
    owner, reporter, staff, track = world
    c = client(reporter)
    data = {
        "track": str(track.pk),
        "key": "complaint-1",
        "contact_email": "private@rights.test",
        "claimant_name": "Claimant",
        "rights_holder": "Rights holder",
        "work": "Original composition",
        "description": "Claim",
        "signature": "Claimant",
        "declarations": {"authority": True, "good_faith": True},
    }
    response = c.post("/api/v1/copyright-complaints/", data, format="json")
    assert response.status_code == 201, response.data
    assert "contact_email" not in response.data and "case" not in response.data
    complaint = CopyrightComplaint.objects.get()
    assert (
        c.post("/api/v1/copyright-complaints/", data, format="json").data["id"]
        == response.data["id"]
    )
    assert public_tracks().filter(pk=track.pk).exists() and not Report.objects.exists()
    decision = {
        "revision": 0,
        "scope": "content",
        "kind": "quarantine",
        "reason": "Reviewed",
        "confirm": True,
    }
    with pytest.raises(APIException):
        services.enforce(staff, complaint.case_id, decision)
    services.decide_copyright(
        staff, complaint.pk, {"revision": 0, "state": "review", "note": "Review begun"}
    )
    services.decide_copyright(
        staff, complaint.pk, {"revision": 1, "state": "accepted", "note": "Decision made"}
    )
    decision["revision"] = 2
    services.enforce(staff, complaint.case_id, decision)
    assert not public_tracks().filter(pk=track.pk).exists()
    assert (
        client(owner).get("/api/v1/copyright-complaints/" + str(complaint.pk) + "/").status_code
        == 404
    )


@pytest.mark.parametrize(
    "declarations", [{}, {"authority": False, "good_faith": True}, {"unexpected": True}]
)
def test_copyright_declarations_are_required(world, declarations):
    from apps.moderation.api import CopyrightInput

    with pytest.raises(Exception):
        CopyrightInput().validate_declarations(declarations)


def test_appeal_independent_reviewer_and_restoration(world):
    owner, reporter, staff, track = world
    case, restriction = enforce(world)
    obj = services.appeal(owner, {"content_action": restriction, "reason": "Please review"})
    assert not public_tracks().filter(pk=track.pk).exists()
    with pytest.raises(APIException):
        services.appeal(owner, {"content_action": restriction, "reason": "Duplicate"})
    with pytest.raises(APIException):
        services.appeal(reporter, {"content_action": restriction, "reason": "Not mine"})
    with pytest.raises(APIException):
        services.review_appeal(
            staff, obj.pk, {"revision": 1, "state": "reversed", "note": "Self review"}
        )
    reviewer = get_user_model().objects.create_user(
        username="senior-reviewer", email="senior@mod.test", is_staff=True, is_superuser=True
    )
    services.review_appeal(
        reviewer, obj.pk, {"revision": 1, "state": "reversed", "note": "Reversed on review"}
    )
    assert public_tracks().filter(pk=track.pk).exists()
    assert AuditEvent.objects.filter(event="appeal.reviewed").exists()


def test_audit_is_append_only_at_orm_and_database(world):
    obj = services.audit(world[2], "test.event", world[3])
    with pytest.raises(ValueError):
        obj.save()
    with pytest.raises(ValueError):
        obj.delete()
    for operation in [
        lambda: AuditEvent.objects.filter(pk=obj.pk).update(event="tampered"),
        lambda: AuditEvent.objects.filter(pk=obj.pk).delete(),
    ]:
        with pytest.raises(DatabaseError), transaction.atomic():
            operation()
    assert AuditEvent.objects.get(pk=obj.pk).event == "test.event"


def test_playlist_restriction_and_comment_disable(world):
    owner, reporter, staff, track = world
    playlist = Playlist.objects.create(owner=owner, title="List", visibility="public")
    case = services.submit_report(
        reporter, {"playlist": playlist, "reason": "spam", "details": "Issue"}
    ).case
    services.enforce(
        staff,
        case.pk,
        {"revision": 0, "scope": "content", "kind": "hide", "reason": "Reviewed", "confirm": True},
    )
    assert not playlists_for(owner).filter(pk=playlist.pk).exists()
    enforce(world, "comments")
    assert (
        client(reporter)
        .post(f"/api/v1/tracks/{track.pk}/comments/", {"body": "New comment"})
        .status_code
        == 403
    )
    assert public_tracks().filter(pk=track.pk).exists()


@pytest.mark.django_db(transaction=True)
def test_concurrent_case_decisions_do_not_overwrite(world):
    case = report_case(world)
    staff_id = world[2].pk

    def change(note):
        close_old_connections()
        try:
            staff = get_user_model().objects.get(pk=staff_id)
            services.transition(
                staff, case.pk, {"revision": 0, "state": "investigating", "note": note}
            )
            return "ok"
        except APIException:
            return "conflict"
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(change, ["A", "B"]))
    assert sorted(results) == ["conflict", "ok"]
    case.refresh_from_db()
    assert case.revision == 1


@pytest.mark.parametrize("outcome", ["upheld", "modified", "referred"])
def test_appeal_outcomes_do_not_silently_restore(world, outcome):
    case, restriction = enforce(world)
    obj = services.appeal(world[0], {"content_action": restriction, "reason": "Review"})
    reviewer = get_user_model().objects.create_user(
        username="independent", email="independent@mod.test", is_staff=True, is_superuser=True
    )
    data = {"revision": 1, "state": outcome, "note": "Reviewed independently"}
    if outcome == "modified":
        data["expires_at"] = timezone.now() + timedelta(hours=1)
    services.review_appeal(reviewer, obj.pk, data)
    assert not public_tracks().filter(pk=world[3].pk).exists()
    obj.refresh_from_db()
    assert obj.state == outcome


def test_overlapping_restrictions_restore_independently(world):
    case, one = enforce(world, "suspend", "account")
    second_case = Case.objects.create(account=world[0], category="spam")
    two = services.enforce(
        world[2],
        second_case.pk,
        {
            "revision": 0,
            "scope": "account",
            "kind": "suspend",
            "reason": "Independent violation",
            "confirm": True,
        },
    )
    services.restore(
        world[2],
        case.pk,
        {
            "revision": 1,
            "scope": "account",
            "action": one.pk,
            "reason": "Reviewed",
            "confirm": True,
        },
    )
    with pytest.raises(APIException):
        require_capability(world[0], "suspend")
    two.expires_at = timezone.now() - timedelta(seconds=1)
    two.save()
    require_capability(world[0], "suspend")


def test_staff_api_permissions_and_auditor_read_only(world):
    staff = world[2]
    c = APIClient()
    authenticate_staff(c, staff)
    case = report_case(world)
    r = c.get("/api/v1/staff/cases/" + str(case.pk) + "/")
    assert r.status_code == 200 and r.data["reports"][0]["details"] == "Needs review"
    assert r.data["updated_at"]
    assert r.data["account_actions"] == r.data["content_actions"] == []
    assert "reporter" not in r.data["reports"][0]
    assert c.get("/api/v1/staff/cases/" + str(case.pk) + "/history/").status_code == 200
    staff.user_permissions.set(
        Permission.objects.filter(codename="read_audit", content_type__app_label="moderation")
    )
    for key in ["_perm_cache", "_user_perm_cache", "_group_perm_cache"]:
        if hasattr(staff, key):
            delattr(staff, key)
    assert c.get("/api/v1/staff/audit/").status_code == 200
    assert c.get("/api/v1/staff/cases/").status_code == 403
    assert (
        c.post(
            "/api/v1/staff/cases/" + str(case.pk) + "/transition/",
            {"revision": 0, "state": "investigating"},
        ).status_code
        == 403
    )


def test_staff_appeal_detail_uses_current_case_and_keeps_public_dto_private(world):
    case, action = enforce(world, scope="account", kind="upload")
    appeal = services.appeal(world[0], {"account_action": action, "reason": "Review the limit"})
    path = f"appeals/{appeal.pk}/"
    private = APIClient()
    authenticate_staff(private, world[2])
    result = private.get(f"/api/v1/staff/{path}")
    assert result.status_code == 200
    assert result["Cache-Control"] == "private, no-store"
    assert result.data["case"]["id"] == case.pk
    assert result.data["case"]["revision"] == 1
    assert result.data["action"]["id"] == str(action.pk)
    assert result.data["action"]["active"] is True
    assert result.data["reason"] == "Review the limit"
    assert "decision" not in result.data
    public = client(world[0]).get(f"/api/v1/{path}")
    assert public.status_code == 200
    assert set(public.data) == {"id", "account_action", "content_action", "state", "created_at"}


@pytest.mark.parametrize("scope,kind", [("content", "suspend"), ("account", "quarantine")])
def test_invalid_enforcement_combinations(world, scope, kind):
    case = report_case(world)
    with pytest.raises(APIException):
        services.enforce(
            world[2],
            case.pk,
            {"revision": 0, "scope": scope, "kind": kind, "reason": "Invalid", "confirm": True},
        )
    assert not ContentRestriction.objects.exists() and not AccountEnforcement.objects.exists()


def test_case_link_preserves_report_provenance(world):
    first = report_case(world)
    other = get_user_model().objects.create_user(
        username="other-reporter", email="other-reporter@mod.test"
    )
    report = services.submit_report(
        other, {"track": world[3], "reason": "abuse", "details": "Related report"}
    )
    previous = report.case_id
    c = APIClient()
    authenticate_staff(c, world[2])
    result = c.post(
        "/api/v1/staff/cases/" + str(first.pk) + "/link-report/",
        {"revision": 0, "report": str(report.pk), "reason": "Same issue"},
    )
    assert result.status_code == 200, result.data
    report.refresh_from_db()
    assert report.case_id == first.pk and Case.objects.filter(pk=previous).exists()
    assert AuditEvent.objects.get(event="report.linked").detail["previous_case"] == str(previous)


def test_content_notices_are_owned_and_do_not_expose_reporter(world):
    _, restriction = enforce(world)
    r = client(world[0]).get("/api/v1/me/content-restrictions/")
    assert r.status_code == 200 and r.data["count"] == 1
    assert r.data["results"][0]["id"] == str(restriction.pk)
    assert "reason" not in r.data["results"][0] and "actor" not in r.data["results"][0]
    assert client(world[1]).get("/api/v1/me/content-restrictions/").data["count"] == 0


@pytest.mark.parametrize("kind", ["comment", "repost"])
def test_individual_social_restrictions_hide_effects(world, kind):
    from apps.social.models import Comment, Repost, Activity
    from apps.social import policy

    owner, reporter, staff, track = world
    if kind == "comment":
        target = Comment.objects.create(user=reporter, track=track, body="Reported text")
    else:
        target = Repost.objects.create(user=reporter, track=track)
    Activity.objects.create(
        actor=reporter, track=track, kind=kind, comment=target if kind == "comment" else None
    )
    case = services.submit_report(
        owner, {kind: target, "reason": "abuse", "details": "Needs review"}
    ).case
    services.enforce(
        staff,
        case.pk,
        {"revision": 0, "scope": "content", "kind": "hide", "reason": "Reviewed", "confirm": True},
    )
    assert not policy.activities().filter(actor=reporter, kind=kind).exists()
    if kind == "comment":
        assert client(owner).get(f"/api/v1/tracks/{track.pk}/comments/").data["count"] == 0
    assert client(owner).get(f"/api/v1/tracks/{track.pk}/").status_code == 200


def test_evidence_hold_prevents_destructive_deletion(world):
    case = report_case(world)
    c = client(world[0])
    assert c.delete(f"/api/v1/tracks/{world[3].pk}/audio/").status_code == 403
    assert c.delete(f"/api/v1/tracks/{world[3].pk}/").status_code == 403
    assert AudioAsset.objects.filter(track=world[3]).exists()
    assert Evidence.objects.filter(case=case).exists()


@pytest.mark.django_db(transaction=True)
def test_additive_upgrade_preserves_existing_reports_and_history():
    from django.db import connection
    from django.db.migrations.executor import MigrationExecutor

    executor = MigrationExecutor(connection)
    latest = executor.loader.graph.leaf_nodes()
    executor.migrate([("moderation", "0001_initial")])
    old = executor.loader.project_state([("moderation", "0001_initial")]).apps
    User = old.get_model("accounts", "User")
    user = User.objects.create(username="legacy-m7", email="legacy-m7@mod.test", password="!")
    report = old.get_model("moderation", "Report").objects.create(
        reporter_id=user.pk, account_id=user.pk, reason="abuse", details="Preserve report"
    )
    action = old.get_model("moderation", "ModerationAction").objects.create(
        report_id=report.pk, staff_id=user.pk, action="investigate", note="Preserve history"
    )
    try:
        executor = MigrationExecutor(connection)
        executor.migrate(latest)
        current = Report.objects.get(pk=report.pk)
        assert current.details == "Preserve report" and current.case.account_id == user.pk
        from apps.moderation.models import ModerationAction

        assert ModerationAction.objects.get(pk=action.pk).note == "Preserve history"
    finally:
        MigrationExecutor(connection).migrate(latest)


@pytest.mark.parametrize(
    "kind,path,data",
    [
        ("upload", "uploads/", {"expected_bytes": 100}),
        ("publish", "publication/", {"status": "published"}),
        ("interaction", "like/", None),
        ("comment", "comments/", {"body": "Restricted post"}),
    ],
)
def test_account_capabilities_block_real_write_endpoints(world, kind, path, data):
    enforce(world, kind, "account")
    c = client(world[0])
    url = f"/api/v1/tracks/{world[3].pk}/" + path
    response = c.put(url) if path == "like/" else c.post(url, data or {})
    assert response.status_code == 403, response.data


def test_copyright_field_policy_is_configurable_and_snapshotted(world, settings):
    from apps.moderation.api import CopyrightInput

    settings.NOCTA_COPYRIGHT_REQUIRED_FIELDS = ["work"]
    c = client(world[1])
    data = {
        "track": str(world[3].pk),
        "key": "policy-example",
        "work": "Identified work",
        "declarations": {"authority": True, "good_faith": True},
    }
    response = c.post("/api/v1/copyright-complaints/", data, format="json")
    assert response.status_code == 201, response.data
    assert CopyrightComplaint.objects.get().policy["required_fields"] == ["work"]
    assert CopyrightInput().fields["contact_email"].required is False


def test_role_changes_and_recovery_are_audited(world):
    from django.core.management import call_command

    staff = world[2]
    admin = get_user_model().objects.create_superuser(
        username="security-admin", email="security-admin@mod.test", password=PASSWORD
    )
    c = APIClient()
    authenticate_staff(c, admin)
    call_command("setup_moderation_roles")
    assert (
        c.post(
            "/api/v1/staff/roles/",
            {
                "account": str(staff.pk),
                "roles": ["Auditor"],
                "reason": "Read-only assignment",
                "confirm": True,
            },
            format="json",
        ).status_code
        == 200
    )
    staff.refresh_from_db()
    assert staff.groups.get().name == "Auditor"
    device = TOTPDevice.objects.create(user=staff, confirmed=True)
    token = issue_session(staff)
    call_command(
        "recover_staff_mfa",
        actor=admin.username,
        target=staff.username,
        reason="Independent identity verification reference",
        confirm=True,
    )
    assert not TOTPDevice.objects.filter(pk=device.pk).exists()
    with pytest.raises(APIException):
        valid_session(token.access_token, staff)
    assert AuditEvent.objects.filter(event="staff.roles.changed").exists()
    assert AuditEvent.objects.filter(event="mfa.recovered").exists()


@pytest.mark.django_db(transaction=True)
def test_duplicate_reports_serialize_on_reporter(world):
    reporter_id = world[1].pk
    track_id = world[3].pk

    def submit(_):
        close_old_connections()
        try:
            reporter = get_user_model().objects.get(pk=reporter_id)
            track = Track.objects.get(pk=track_id)
            return services.submit_report(
                reporter, {"track": track, "reason": "spam", "details": "Same issue"}
            ).pk
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as executor:
        ids = list(executor.map(submit, range(2)))
    assert ids[0] == ids[1]
    assert Case.objects.count() == Report.objects.count() == 1


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize(
    ("change", "expected"),
    [("revoke_session", 401), ("remove_admin", 403), ("promote_target", 400)],
)
def test_staff_role_change_rechecks_authorization_after_validation(
    world, monkeypatch, change, expected
):
    from threading import Event

    from django.core.management import call_command

    from apps.accounts.sessions import revoke_session
    from apps.moderation import api

    user_model = get_user_model()
    target = world[2]
    admin = user_model.objects.create_superuser(
        username="boundary-admin", email="boundary-admin@mod.test", password=PASSWORD
    )
    token = authenticate_staff(APIClient(), admin)
    call_command("setup_moderation_roles")
    permissions = set(target.user_permissions.values_list("pk", flat=True))
    validated = api.validated
    validation_complete = Event()
    state_changed = Event()

    def coordinate(view, request):
        data = validated(view, request)
        validation_complete.set()
        assert state_changed.wait(timeout=15), "timed out waiting for fixture state change"
        return data

    monkeypatch.setattr(api, "validated", coordinate)

    def send():
        close_old_connections()
        try:
            auth_client = APIClient()
            auth_client.credentials(HTTP_AUTHORIZATION="Bearer " + str(token.access_token))
            return auth_client.post(
                "/api/v1/staff/roles/",
                {
                    "account": str(target.pk),
                    "roles": ["Auditor"],
                    "reason": "Synthetic role assignment",
                    "confirm": True,
                },
                format="json",
            ).status_code
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=1) as pool:
        result = pool.submit(send)
        try:
            assert validation_complete.wait(timeout=15), (
                "staff role request failed before validation"
            )
            if change == "revoke_session":
                revoke_session(admin, token["sid"])
            elif change == "remove_admin":
                user_model.objects.filter(pk=admin.pk).update(is_superuser=False)
            else:
                user_model.objects.filter(pk=target.pk).update(is_superuser=True)
        finally:
            state_changed.set()
        assert result.result(timeout=15) == expected

    target.refresh_from_db()
    assert target.token_version == 0
    assert not target.groups.exists()
    assert set(target.user_permissions.values_list("pk", flat=True)) == permissions
    assert not AuditEvent.objects.filter(event="staff.roles.changed").exists()
