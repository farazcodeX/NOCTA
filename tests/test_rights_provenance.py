import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import DatabaseError, close_old_connections, connection, transaction
from django.db.migrations.exceptions import IrreversibleError
from django.db.migrations.executor import MigrationExecutor
from rest_framework.test import APIClient

from apps.accounts.sessions import issue_session
from apps.audio.models import AudioAsset
from apps.audio.services import process_one
from apps.catalog.models import Track
from apps.moderation.models import Case
from apps.rights.models import RightsDecision, TrackRightsRecord, UploadRightsDeclaration
from apps.rights.terms import DECLARATION_TEXT, TERMS_TEXT
from tests.moderation_helpers import authenticate_staff
from tests.rights_helpers import declaration
from tests.test_audio import make_file


def client(user):
    api = APIClient()
    api.force_authenticate(user)
    return api


@pytest.fixture
def setup(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path / "private"
    user = get_user_model().objects.create_user(
        username="owner", email="owner@example.test", verified=True
    )
    api = client(user)
    response = api.post("/api/v1/tracks/", {"title": "Fixture"}, format="json")
    assert response.status_code == 201, response.data
    return user, api, "/api/v1/tracks/" + str(response.data["id"]) + "/"


def transfer(api, response, data):
    assert response.status_code == 201, response.data
    path = "/api/v1/uploads/" + str(response.data["id"]) + "/"
    assert (
        api.put(
            path + "content/", {"file": SimpleUploadedFile("tone.wav", data)}, format="multipart"
        ).status_code
        == 200
    )
    assert api.post(path + "complete/").status_code == 202
    assert process_one()
    return api.get(path).data


def amend(api, track, expected, **fields):
    return api.post(
        track + "rights/", {**declaration(), "expected_record": expected, **fields}, format="json"
    )


@pytest.mark.django_db
def test_upload_without_declaration_stays_draft_until_owner_re_attiests(setup, tmp_path):
    _, api, track = setup
    assert api.get(track + "rights/").data["status"] == "undeclared"
    data = make_file(tmp_path, "wav").read()
    kwargs = {"format": "json", "HTTP_IDEMPOTENCY_KEY": "original"}
    response = api.post(track + "uploads/", {"expected_bytes": len(data)}, **kwargs)
    assert transfer(api, response, data)["state"] == "ready"
    for target, method in [(track, api.patch), (track + "publication/", api.post)]:
        assert method(target, {"status": "published"}, format="json").status_code == 400
    previous = api.get(track + "rights/").data["record"]
    sealed = amend(api, track, previous["id"], evidence_reference="private-fixture-ref")
    assert sealed.status_code == 200, sealed.data
    record = sealed.data["record"]
    assert record["version"] == previous["version"] + 1
    assert record["declaration_text"] == DECLARATION_TEXT and record["terms_text"] == TERMS_TEXT
    assert "evidence_reference" not in record
    assert amend(api, track, previous["id"]).status_code == 409
    assert (
        api.post(track + "uploads/", {"expected_bytes": len(data)}, **kwargs).data["id"]
        == response.data["id"]
    )
    assert api.patch(track, {"status": "published", "visibility": "public"}).status_code == 200
    public = APIClient().get(track)
    assert public.status_code == 200
    assert "rights" not in public.data and "private-fixture-ref" not in str(public.data)


@pytest.mark.django_db
def test_declaration_idempotency_and_immutable_historical_versions(setup, tmp_path, monkeypatch):
    _, api, track = setup
    data = make_file(tmp_path, "wav").read()
    payload = {"expected_bytes": len(data), "rights_declaration": declaration()}
    kwargs = {"format": "json", "HTTP_IDEMPOTENCY_KEY": "declared"}
    missing_ack = declaration()
    missing_ack["answers"]["producer_clearance_acknowledged"] = False
    assert (
        api.post(
            track + "uploads/", {**payload, "rights_declaration": missing_ack}, **kwargs
        ).status_code
        == 400
    )
    assert not UploadRightsDeclaration.objects.exists()
    first = api.post(track + "uploads/", payload, **kwargs)
    assert api.post(track + "uploads/", payload, **kwargs).data["id"] == first.data["id"]
    assert (
        api.post(
            track + "uploads/",
            {**payload, "rights_declaration": {**declaration(), "evidence_reference": "changed"}},
            **kwargs,
        ).status_code
        == 409
    )
    assert transfer(api, first, data)["state"] == "ready"
    previous = api.get(track + "rights/").data["record"]
    monkeypatch.setattr("apps.rights.services.TERMS_TEXT", "Subsequent fixture wording")
    amended = amend(api, track, previous["id"])
    snapshots = list(UploadRightsDeclaration.objects.order_by("version"))
    assert [row.version for row in snapshots] == [1, 2]
    assert snapshots[0].terms_text == TERMS_TEXT
    assert (
        snapshots[1].terms_text
        == amended.data["record"]["terms_text"]
        == "Subsequent fixture wording"
    )
    assert api.post(track + "uploads/", payload, **kwargs).data["id"] == first.data["id"]
    pk = amended.data["record"]["id"]
    assert str(TrackRightsRecord.objects.get(pk=pk).previous_id) == str(previous["id"])
    for model in (TrackRightsRecord, UploadRightsDeclaration):
        with pytest.raises(DatabaseError), transaction.atomic():
            model.objects.update(terms_text="tampered")
        with pytest.raises(DatabaseError), transaction.atomic():
            model.objects.order_by("-version").first().delete()


@pytest.mark.django_db
def test_published_replacement_and_staff_decisions_keep_separate_authority(setup, tmp_path):
    user, api, track = setup
    data = make_file(tmp_path, "wav").read()
    initial = api.post(
        track + "audio/",
        {
            "file": SimpleUploadedFile("tone.wav", data),
            "rights_declaration": json.dumps(
                {**declaration(), "evidence_reference": "protected_fixture"}
            ),
        },
        format="multipart",
    )
    assert initial.status_code == 202, initial.data
    assert process_one()
    assert api.patch(track, {"status": "published", "visibility": "public"}).status_code == 200
    api.force_authenticate(user, issue_session(user).access_token)
    ticket = api.post(track + "playback-ticket/")
    assert ticket.status_code == 200, ticket.data
    version = AudioAsset.objects.get().active_version_id
    missing = api.post(track + "uploads/", {"replace": True, "expected_bytes": len(data)})
    assert transfer(api, missing, data)["state"] == "rejected"
    assert AudioAsset.objects.get().active_version_id == version

    owner_record = api.get(track + "rights/").data["record"]
    staff_path = "/api/v1/staff/" + track.removeprefix("/api/v1/") + "rights/"
    decision = {
        "record": owner_record["id"],
        "kind": "disputed",
        "reason": "Confidential fixture note",
        "previous_decision": None,
    }
    other = get_user_model().objects.create_user(
        username="unprivileged", email="outsider@example.test"
    )
    assert client(other).get(track + "rights/").status_code == 404
    assert api.post(staff_path, decision, format="json").status_code == 403
    staff = get_user_model().objects.create_user(
        username="reviewer", email="reviewer@example.test", is_staff=True
    )
    operator = APIClient()
    assert client(staff).get(staff_path).status_code == 403
    token = authenticate_staff(operator, staff)
    operator.force_authenticate(get_user_model().objects.get(pk=staff.pk), token.access_token)
    response = operator.post(staff_path, decision, format="json")
    assert response.status_code == 201, response.data
    assert "reason" not in response.data and "actor" not in response.data
    assert operator.post(staff_path, decision, format="json").status_code == 409
    for path in ("stream/", "waveform/"):
        assert api.get(track + path).status_code == 403
    assert api.post(track + "playback-ticket/").status_code == 403
    denied_ticket = APIClient().get(ticket.data["url"], HTTP_RANGE="bytes=0-9")
    assert denied_ticket.status_code == 403
    assert "Content-Range" not in denied_ticket and "X-Accel-Redirect" not in denied_ticket
    assert APIClient().head(ticket.data["url"]).status_code == 403
    changed = amend(api, track, owner_record["id"])
    assert changed.data["status"] == "disputed"
    assert Track.objects.get(owner=user).status == "published"
    assert api.get(track + "rights/").data["status"] == "disputed"
    versions = operator.get(staff_path).data["results"]
    assert len(versions) >= 2
    history = operator.get(staff_path.replace("/rights/", "/upload-declarations/")).data["results"]
    assert len(history) == 2 and "protected_fixture" not in str(history)
    case = Case.objects.create(
        track=Track.objects.create(owner=user, title="Different"), category="copyright"
    )
    current = changed.data["record"]["id"]
    assert (
        operator.post(
            staff_path, {**decision, "record": current, "case": case.pk}, format="json"
        ).status_code
        == 404
    )
    result = operator.post(
        staff_path, {**decision, "record": current, "kind": "resolved"}, format="json"
    )
    assert result.status_code == 201
    assert api.get(track + "stream/").status_code == 200
    expired = amend(
        api,
        track,
        current,
        answers={
            **declaration()["answers"],
            "expires_on": "2020-01-01",
        },
    )
    assert expired.data["status"] == "expired"
    assert api.get(track + "stream/").status_code == 403
    with pytest.raises(DatabaseError), transaction.atomic():
        RightsDecision.objects.update(kind="reviewed")


@pytest.mark.django_db(transaction=True)
def test_competing_amendments_and_rollback(setup, monkeypatch):
    user, api, track = setup
    item = Track.objects.get(owner=user)
    AudioAsset.objects.create(
        track=item,
        state="ready",
        original_key="fixture",
        original_bytes=1,
        reserved_bytes=1,
    )
    from apps.rights import services

    expected = api.get(track + "rights/").data["record"]["id"]

    def fail(*args, **kwargs):
        raise RuntimeError("fixture rollback")

    with monkeypatch.context() as patch:
        patch.setattr(services, "append_record", fail)
        with pytest.raises(RuntimeError, match="rollback"):
            amend(api, track, expected)
    assert item.rights_records.count() == 1

    def submit():
        close_old_connections()
        try:
            return amend(client(user), track, expected).status_code
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(lambda _: submit(), range(2))) == [200, 409]
    assert list(item.rights_records.order_by("version").values_list("version", flat=True)) == [1, 2]


@pytest.mark.django_db(transaction=True)
def test_legacy_backfill_and_guarded_reverse():
    previous = ("rights", "0001_initial")
    latest = ("rights", "0002_seed_and_protect")
    executor = MigrationExecutor(connection)
    executor.migrate([previous])
    try:
        owner = get_user_model().objects.create_user(username="historical", verified=True)
        track = Track.objects.create(
            owner=owner,
            title="Legacy",
            status="published",
            visibility="public",
            artwork="artwork/test.png",
        )
        version = track.media_versions.create(
            original_key="private/old", original_bytes=1, reserved_bytes=1
        )
        asset = AudioAsset.objects.create(
            track=track,
            original_key="private/old",
            active_version=version,
            original_bytes=1,
            reserved_bytes=1,
            state="ready",
        )
        case = Case.objects.create(track=track, category="copyright")
        MigrationExecutor(connection).migrate([latest])
        record = TrackRightsRecord.objects.get(track=track)
        assert record.source == "legacy_unverified" and record.media_version_id == version.pk
        assert record.declared_by_id is None and record.accepted_at is None
        assert not UploadRightsDeclaration.objects.exists() and not RightsDecision.objects.exists()
        track.refresh_from_db()
        asset.refresh_from_db()
        assert track.status == "published" and track.artwork.name == "artwork/test.png"
        assert asset.active_version_id == version.pk and Case.objects.filter(pk=case.pk).exists()
        assert (
            client(owner)
            .post(f"/api/v1/tracks/{track.pk}/publication/", {"status": "published"})
            .status_code
            == 200
        )
        MigrationExecutor(connection).migrate([previous])
        assert not TrackRightsRecord.objects.filter(track=track).exists()
        assert (
            Track.objects.filter(pk=track.pk).exists()
            and AudioAsset.objects.filter(pk=asset.pk).exists()
        )
        MigrationExecutor(connection).migrate([latest])
        record = TrackRightsRecord.objects.get(track=track)
        assert amend(client(owner), f"/api/v1/tracks/{track.pk}/", record.pk).status_code == 200
        with pytest.raises(IrreversibleError):
            MigrationExecutor(connection).migrate([previous])
    finally:
        MigrationExecutor(connection).migrate([latest])
