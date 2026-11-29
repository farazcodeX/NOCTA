import signal

import pytest
from django.core.management import call_command

from apps.audio.management.commands import process_audio


@pytest.fixture
def sigterm_guard():
    def unexpected_sigterm(*_):
        pytest.fail("The audio command did not install its SIGTERM handler")

    previous = signal.signal(signal.SIGTERM, unexpected_sigterm)
    try:
        yield
    finally:
        signal.signal(signal.SIGTERM, previous)


def test_sigterm_finishes_current_audio_cycle(monkeypatch, sigterm_guard):
    previous = signal.getsignal(signal.SIGTERM)
    cycles = []

    def process_one():
        if cycles:
            pytest.fail("Started a second audio cycle")
        cycles.append("started")
        signal.raise_signal(signal.SIGTERM)
        cycles.append("finished")
        return True

    monkeypatch.setattr(process_audio.cache, "set", lambda *_: None)
    monkeypatch.setattr(process_audio, "process_one", process_one)
    call_command("process_audio")

    assert cycles == ["started", "finished"]
    assert signal.getsignal(signal.SIGTERM) == previous


def test_sigterm_during_heartbeat_prevents_next_claim(monkeypatch, sigterm_guard):
    def heartbeat(*_):
        signal.raise_signal(signal.SIGTERM)

    def unexpected_claim():
        pytest.fail("Started a claim after receiving SIGTERM")

    monkeypatch.setattr(process_audio.cache, "set", heartbeat)
    monkeypatch.setattr(process_audio, "process_one", unexpected_claim)
    call_command("process_audio")


def test_audio_once_runs_one_cycle_without_installing_a_signal_handler(monkeypatch):
    previous = signal.getsignal(signal.SIGTERM)
    calls = []

    def process_one():
        calls.append(signal.getsignal(signal.SIGTERM))
        return True

    monkeypatch.setattr(process_audio.cache, "set", lambda *_: None)
    monkeypatch.setattr(process_audio, "process_one", process_one)
    call_command("process_audio", once=True)

    assert calls == [previous]
