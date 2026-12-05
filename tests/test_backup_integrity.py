import json

import pytest

from nocta.operations import backup
from scripts import verify_recovery


@pytest.mark.parametrize("kind", ["missing", "file", "symlink", "nested_output"])
def test_invalid_media_source_fails_before_database_access(tmp_path, monkeypatch, kind):
    media = tmp_path / "media"
    destination = tmp_path / "backups"
    if kind == "file":
        media.touch()
    elif kind == "symlink":
        real_media = tmp_path / "real-media"
        real_media.mkdir()
        media.symlink_to(real_media, target_is_directory=True)
    elif kind == "nested_output":
        media.mkdir()
        destination = media / "backups"

    def unexpected_database_access(*args):
        pytest.fail("Invalid paths must be rejected before connecting to the database")

    monkeypatch.setattr(backup, "query", unexpected_database_access)
    with pytest.raises(ValueError, match="(?i)media source"):
        backup.create(destination, media, quiesced=True, plaintext_drill=True)
    assert not destination.exists()


@pytest.fixture
def payload(tmp_path, monkeypatch):
    media = tmp_path / "media"
    media.mkdir()
    (media / "originals").mkdir()
    (media / "originals" / "source").write_bytes(b"abc")
    (media / "empty").touch()
    target = tmp_path / "payload"
    target.mkdir()
    (target / "database.dump").write_bytes(b"database")
    backup.pack_media(media, target / "media.tar")
    manifest = {
        "format": 2,
        "quiesced": True,
        "source_postgresql_version_num": 170012,
        "database_bytes": 8,
        "media": {"files": 2, "bytes": 3},
        "sha256": {name: backup.digest(target / name) for name in ("database.dump", "media.tar")},
    }
    monkeypatch.setattr(backup, "run", lambda *args, **kwargs: None)
    return target, manifest


def test_manifest_verifies_media_and_accepts_legacy_format(payload):
    target, manifest = payload
    manifest_file = target / "manifest.json"
    manifest_file.write_text(json.dumps(manifest))
    assert backup.verify_inner(target) == manifest
    legacy = {"format": 1, "sha256": manifest["sha256"]}
    manifest_file.write_text(json.dumps(legacy))
    assert backup.verify_inner(target) == legacy


@pytest.mark.parametrize("component", ["database.dump", "media.tar"])
def test_missing_components_never_verify(payload, component):
    target, manifest = payload
    (target / "manifest.json").write_text(json.dumps(manifest))
    (target / component).unlink()
    with pytest.raises(FileNotFoundError):
        backup.verify_inner(target)


@pytest.mark.parametrize(
    ("field", "bad_value", "expected"),
    [
        ("database_bytes", 7, "database metadata"),
        ("media", {"files": 1, "bytes": 3}, "media metadata"),
        ("media", {"files": 2, "bytes": 2}, "media metadata"),
    ],
)
def test_incorrect_metadata_never_verifies(payload, field, bad_value, expected):
    target, manifest = payload
    manifest[field] = bad_value
    (target / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match=expected):
        backup.verify_inner(target)


@pytest.mark.parametrize(
    ("key", "invalid_value"),
    [
        ("DJANGO_SETTINGS_MODULE", "nocta.settings.production"),
        ("POSTGRES_HOST", "database.example.test"),
        ("POSTGRES_DB", "nocta"),
        ("POSTGRES_DB", "nocta_recovery_dst_0123456789"),
    ],
)
def test_direct_seed_refuses_unsafe_database_context(tmp_path, monkeypatch, key, invalid_value):
    monkeypatch.setenv("DJANGO_SETTINGS_MODULE", "nocta.settings.test")
    monkeypatch.setenv("POSTGRES_HOST", "127.0.0.1")
    monkeypatch.setenv("POSTGRES_DB", "nocta_recovery_src_0123456789")
    monkeypatch.setenv(key, invalid_value)
    monkeypatch.setattr(
        "sys.argv",
        [
            "verify_recovery.py",
            "--phase",
            "seed",
            "--state",
            str(tmp_path / "state"),
            "--stored-fixture",
        ],
    )

    def unexpected_child(*args):
        pytest.fail("Unsafe recovery context reached the seed phase")

    monkeypatch.setattr(verify_recovery, "child", unexpected_child)
    with pytest.raises(SystemExit) as error:
        verify_recovery.main()
    assert error.value.code == 2


@pytest.mark.parametrize("args", [[], ["--stored-fixture", "--postgres-container", "test"]])
def test_rehearsal_refuses_a_nonloopback_database(monkeypatch, args):
    monkeypatch.setenv("POSTGRES_HOST", "database.example.test")
    monkeypatch.setattr("sys.argv", ["verify_recovery.py", *args])
    monkeypatch.setattr(verify_recovery, "load_local_env", lambda *_: None)

    def unexpected_connection(*args, **kwargs):
        pytest.fail("The recovery drill must not connect to a non-loopback database")

    monkeypatch.setattr(verify_recovery.psycopg, "connect", unexpected_connection)
    with pytest.raises(SystemExit) as error:
        verify_recovery.main()
    assert error.value.code == 2
