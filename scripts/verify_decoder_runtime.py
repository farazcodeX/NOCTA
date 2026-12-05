"""Fail-closed real decoder smoke check for a proposed Linux/container runtime."""

import argparse
import subprocess
import wave
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main():
    from django.conf import settings

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-apparmor", action="store_true")
    args = parser.parse_args()

    settings.configure(
        NOCTA_REQUIRE_DECODER_APPARMOR=args.require_apparmor,
        NOCTA_MEDIA_MEMORY=536870912,
        NOCTA_MEDIA_SCRATCH=268435456,
        MAX_AUDIO_SECONDS=3600,
        NOCTA_ALLOWED_CODECS=["pcm_s16le", "mp3"],
        NOCTA_WAVEFORM_PEAKS=1000,
    )
    from apps.audio.decoder import inspect, peaks, run

    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        source = work / "synthetic.wav"
        with wave.open(str(source), "wb") as sample:
            sample.setparams((1, 2, 44100, 0, "NONE", "not compressed"))
            sample.writeframes(b"\x00\x00" * 44100)
        assert inspect(source, work)["codec"] == "pcm_s16le"
        run(
            "ffmpeg",
            [
                "-v",
                "error",
                "-i",
                "/work/input",
                "-map_metadata",
                "-1",
                "-ac",
                "2",
                "-ar",
                "44100",
                "-b:a",
                "128000",
                "-threads",
                "1",
                "/work/output/playback.mp3",
            ],
            source,
            work,
            timeout=20,
        )
        playback = work / "playback.mp3"
        assert inspect(playback, work)["codec"] == "mp3"
        run(
            "ffmpeg",
            [
                "-v",
                "error",
                "-i",
                "/work/input",
                "-ac",
                "1",
                "-ar",
                "8000",
                "-f",
                "s16le",
                "-threads",
                "1",
                "/work/output/waveform.pcm",
            ],
            playback,
            work,
            timeout=20,
        )
        assert peaks(work / "waveform.pcm")
    print("PASS isolated FFprobe, MP3 rendition, output probe and waveform decode")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        # This helper processes only its own synthetic fixture, never user media.
        # The production worker continues to keep raw decoder output private.
        detail = (error.stderr or b"")[:4096].decode("utf-8", errors="replace")
        print(
            f"Decoder runtime preflight failed (exit {error.returncode}): {detail}", file=sys.stderr
        )
        raise SystemExit(1) from None
