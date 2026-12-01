import io
import os
import subprocess
import sys
from pathlib import Path

import pytest
from django.core.management import CommandError, call_command

from apps.audio import decoder, decoder_guard
from apps.audio.storage import LocalPrivateStorage
from nocta import worker_isolation


def test_policy_transition_and_compose_reference():
    root = Path(__file__).resolve().parents[1]
    worker = (root / "deploy/apparmor/nocta-media-worker.apparmor").read_text()
    child = (root / "deploy/apparmor/nocta-media-decoder.apparmor").read_text()
    compose = (root / "deploy/compose.production.yaml").read_text()
    image = (root / "Dockerfile").read_text().split("FROM runtime AS production\n")[1]
    assert "RUN ln /usr/local/bin/python3.12 /usr/local/bin/nocta-decoder-python" in image
    assert image.rstrip().endswith("USER nocta")
    for profile in (worker, child):
        assert "abi <abi/4.0>," in profile
    assert f"profile {worker_isolation.WORKER_PROFILE} " in worker
    assert f"profile {worker_isolation.DECODER_PROFILE} " in child
    assert (
        '/usr/local/bin/nocta-decoder-python Px -> "nocta-media-worker//&nocta-media-decoder",'
        in worker
    )
    assert f"apparmor={worker_isolation.WORKER_PROFILE}" in compose
    assert "deny network," in child
    assert "/work/input r," in child
    assert "/work/bin/{ffmpeg,ffprobe} mrix," in child
    assert "/** mrwkl" not in child
    assert "attach_disconnected" not in child
    for fallback in (" pix", " pux", " Pix", " PUx", " ux", " Ux"):
        assert fallback not in worker + child


@pytest.mark.parametrize("label", ["unconfined", "nocta-media-worker (complain)", None])
def test_production_worker_refuses_to_start_without_exact_enforce_label(
    monkeypatch, settings, tmp_path, label
):
    settings.NOCTA_REQUIRE_DECODER_APPARMOR = True
    path = tmp_path / "label"
    if label is not None:
        path.write_text(label)
    monkeypatch.setattr(worker_isolation, "CURRENT_LABEL", path)
    with pytest.raises(CommandError, match="profile is not enforcing"):
        call_command("process_audio", once=True)


def test_production_decoder_uses_guard_and_rejects_other_programs(monkeypatch, settings, tmp_path):
    settings.NOCTA_REQUIRE_DECODER_APPARMOR = True
    monkeypatch.setattr(
        decoder, "enforcing", lambda profile: profile == worker_isolation.WORKER_PROFILE
    )
    for name in ("DJANGO_SECRET_KEY", "POSTGRES_PASSWORD", "EMAIL_HOST_PASSWORD", "LD_PRELOAD"):
        monkeypatch.setenv(name, "synthetic-secret")
    monkeypatch.setenv("PATH", str(tmp_path))
    calls = []

    def process(command, **kwargs):
        calls.append((command, kwargs))
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(decoder.subprocess, "run", process)
    with pytest.raises(ValueError, match="Unexpected production decoder"):
        decoder.run("other", [], tmp_path / "media", tmp_path, timeout=1)
    decoder.run("ffprobe", [], tmp_path / "media", tmp_path, timeout=1)

    [(command, options)] = calls
    assert command[0] == "/usr/bin/bwrap"
    assert options["env"] == {"PATH": "/usr/bin:/bin", "LANG": "C"}
    assert "synthetic-secret" not in repr(command)
    assert not options.get("shell")
    assert command[-9:-5] == [
        "/usr/local/bin/nocta-decoder-python",
        "-I",
        "-S",
        "/work/decoder-guard.py",
    ]
    assert all(name.startswith(".decoder-") for name in command[-5:-3])
    assert command[-3:] == ["/work/bin/ffprobe", "-threads", "1"]
    assert command[command.index("--proc") + 1] == "/proc"
    assert "--clearenv" in command


def test_production_image_requires_profiles_even_with_other_settings(
    settings, monkeypatch, tmp_path
):
    settings.NOCTA_REQUIRE_DECODER_APPARMOR = False
    marker = tmp_path / "nocta-decoder-python"
    marker.touch()
    monkeypatch.setattr(decoder, "PRODUCTION_LAUNCHER", marker)
    monkeypatch.setattr(decoder, "enforcing", lambda profile: False)
    monkeypatch.setattr(
        decoder.subprocess, "run", lambda *args, **kw: pytest.fail("Started decoder")
    )

    with pytest.raises(PermissionError, match="profile is not enforcing"):
        decoder.run("ffprobe", [], tmp_path / "media", tmp_path, timeout=1)


@pytest.mark.parametrize(
    ("label", "binary", "allowed"),
    [
        ("nocta-media-decoder//&nocta-media-worker (enforce)", "/work/bin/ffmpeg", True),
        ("nocta-media-worker//&nocta-media-decoder (enforce)", "/work/bin/ffprobe", True),
        ("nocta-media-decoder (enforce)", "/work/bin/ffmpeg", False),
        ("nocta-media-decoder//&nocta-media-worker (mixed)", "/work/bin/ffmpeg", False),
        ("nocta-media-decoder (complain)", "/work/bin/ffmpeg", False),
        ("unconfined", "/work/bin/ffprobe", False),
        ("nocta-media-decoder (enforce)", "/usr/bin/other", False),
    ],
)
def test_decoder_guard_requires_enforce_and_known_tools(monkeypatch, label, binary, allowed):
    class ExecReached(Exception):
        pass

    def exec_tool(path, argv):
        assert path == binary
        assert argv == [binary, "-v", "error"]
        raise ExecReached

    monkeypatch.setattr(
        decoder_guard, "open", lambda *_args, **_kwargs: io.StringIO(label), raising=False
    )
    redirects = []
    monkeypatch.setattr(decoder_guard, "redirect", lambda name, fd: redirects.append((name, fd)))
    monkeypatch.setattr(decoder_guard.os, "execv", exec_tool)
    monkeypatch.setattr(
        sys, "argv", ["guard.py", ".decoder-out", ".decoder-err", binary, "-v", "error"]
    )
    if allowed:
        with pytest.raises(ExecReached):
            decoder_guard.main()
        assert redirects == [(".decoder-out", 1), (".decoder-err", 2)]
    else:
        assert decoder_guard.main() == 126
        assert not redirects


@pytest.mark.parametrize("kind", ["symbolic", "hard", "fifo"])
def test_nonregular_or_linked_decoder_outputs_are_rejected(tmp_path, settings, kind):
    settings.MEDIA_ROOT = tmp_path / "media"
    store = LocalPrivateStorage()
    fixture = tmp_path / "fixture"
    fixture.write_bytes(b"benign")
    with store.workspace() as work:
        output = work / "playback.mp3"
        if kind == "symbolic":
            output.symlink_to(fixture)
        elif kind == "hard":
            os.link(fixture, output)
        else:
            os.mkfifo(output)
        with pytest.raises(decoder.InvalidMedia, match="Unsafe decoder output"):
            decoder.output_size(output)
        with pytest.raises((ValueError, OSError)):
            store.put_file("playback/candidate.mp3", output)
        assert not store.path("playback/candidate.mp3").exists()
    assert not work.exists()


def test_publication_rejects_replaced_output_after_initial_validation(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path / "media"
    store = LocalPrivateStorage()
    target = tmp_path / "unrelated-fixture"
    target.write_bytes(b"synthetic fixture")
    with store.workspace() as work:
        source = work / "playback.mp3"
        source.write_bytes(b"candidate")
        assert decoder.output_size(source) == 9
        source.unlink()
        source.symlink_to(target)
        with pytest.raises(OSError):
            store.put_file("playback/replaced.mp3", source)
        assert not store.path("playback/replaced.mp3").exists()
    assert target.read_bytes() == b"synthetic fixture"
