"""Fail-closed Bubblewrap decoder, without app files, credentials or network."""

import json
import math
import os
import subprocess
import tempfile

from django.conf import settings


class InvalidMedia(ValueError):
    pass


def run(binary, arguments, source, workspace, *, timeout):
    # Codec output threads alone do not constrain FFmpeg's filter pools. Automatic
    # pools scale with visible CPUs, even under Docker CPU quotas, and their stacks
    # can exhaust the decoder address-space bound before processing any audio.
    if binary in {"ffmpeg", "ffprobe"}:
        arguments = ["-threads", "1", *arguments]  # input/probe codec context
    if binary == "ffmpeg":
        arguments = ["-filter_threads", "1", "-filter_complex_threads", "1", *arguments]

    command = [
        "bwrap",
        "--unshare-all",
        "--die-with-parent",
        "--new-session",
        "--ro-bind",
        "/usr",
        "/usr",
        "--symlink",
        "usr/lib",
        "/lib",
        "--symlink",
        "usr/lib64",
        "/lib64",
        "--symlink",
        "usr/bin",
        "/bin",
        "--dir",
        "/etc",
        "--ro-bind",
        "/etc/alternatives",
        "/etc/alternatives",
        "--ro-bind",
        "/etc/ld.so.cache",
        "/etc/ld.so.cache",
        "--dev",
        "/dev",
        "--tmpfs",
        "/tmp",
        "--dir",
        "/work",
        "--ro-bind",
        str(source),
        "/work/input",
        "--bind",
        str(workspace),
        "/work/output",
        "--chdir",
        "/work",
        "--clearenv",
        "--setenv",
        "PATH",
        "/usr/bin:/bin",
        "--setenv",
        "OPENBLAS_NUM_THREADS",
        "1",
        "--",
        "/usr/bin/prlimit",
        f"--as={settings.NOCTA_MEDIA_MEMORY}",
        # glibc sizes new pthread stacks from the limit at process startup.
        # Large host defaults (e.g. 64MiB) exhaust our 512MiB address space
        # even with single-thread codecs: FFmpeg also needs pipeline threads.
        "--stack=8388608",
        "--cpu=600",
        f"--fsize={settings.NOCTA_MEDIA_SCRATCH}",
        "--nofile=64",
        "--",
        "/usr/bin/" + binary,
        *arguments,
    ]
    # Keep decoder output out of the worker heap. Anonymous spool files inherit
    # the decoder's per-file rlimit and disappear as soon as their handles close.
    with (
        tempfile.TemporaryFile(dir=workspace) as stdout,
        tempfile.TemporaryFile(dir=workspace) as stderr,
    ):
        result = subprocess.run(
            command,
            stdin=subprocess.DEVNULL,
            stdout=stdout,
            stderr=stderr,
            timeout=timeout,
            start_new_session=True,
            env={"PATH": "/usr/bin:/bin", "LANG": "C"},
        )
        if result.returncode:
            stderr.seek(0)
            raise subprocess.CalledProcessError(result.returncode, binary, stderr=stderr.read(256))
        stdout.seek(0)
        # Only the selected probe fields are consumed; FFmpeg writes media to files.
        result.stdout = stdout.read(65537)
        if len(result.stdout) > 65536:
            raise InvalidMedia("Unexpected decoder response size")
        return result


def inspect(source, workspace):
    result = run(
        "ffprobe",
        [
            "-v",
            "error",
            "-protocol_whitelist",
            "file,pipe",
            "-format_whitelist",
            "mp3,wav,flac,aac,mov,ogg",
            "-show_entries",
            "format=duration,format_name,bit_rate,size:stream=codec_type,codec_name,sample_rate,channels,bit_rate,bits_per_raw_sample:stream_disposition=attached_pic",
            "-of",
            "json",
            "/work/input",
        ],
        source,
        workspace,
        timeout=20,
    )
    try:
        data = json.loads(result.stdout)
        streams = data["streams"]
        if not isinstance(data["format"], dict):
            raise ValueError()
        if not isinstance(streams, list) or not all(isinstance(s, dict) for s in streams):
            raise ValueError()
        audio = [s for s in streams if s.get("codec_type") == "audio"]
        if len(audio) != 1 or audio[0]["codec_name"] not in settings.NOCTA_ALLOWED_CODECS:
            raise ValueError()
        if any(not isinstance(s.get("disposition", {}), dict) for s in streams):
            raise ValueError()
        if any(
            s.get("codec_type") != "audio" and not s.get("disposition", {}).get("attached_pic")
            for s in streams
        ):
            raise ValueError()
        duration = float(data["format"]["duration"])
        rate = int(audio[0]["sample_rate"])
        channels = int(audio[0]["channels"])
        bitrate = int(audio[0].get("bit_rate") or data["format"].get("bit_rate") or 0)
        if not math.isfinite(duration) or not 0 < duration <= settings.MAX_AUDIO_SECONDS:
            raise ValueError()
        if not 8000 <= rate <= 384000 or not 1 <= channels <= 8 or not 0 < bitrate <= 50000000:
            raise ValueError()
        return {
            "duration": duration,
            "codec": audio[0]["codec_name"],
            "sample_rate": rate,
            "channels": channels,
            "bitrate": bitrate,
            "container": data["format"]["format_name"],
            "bit_depth": int(audio[0].get("bits_per_raw_sample") or 0) or None,
        }
    except (ValueError, KeyError, TypeError, OverflowError):
        raise InvalidMedia("Unsupported or invalid audio metadata") from None


def peaks(path):
    # Bounded memory, including the longest permitted source.
    import array

    count = path.stat().st_size // 2
    if not count:
        raise InvalidMedia("Empty decoded audio")
    stride = max(1, math.ceil(count / settings.NOCTA_WAVEFORM_PEAKS))
    result = []
    with path.open("rb") as source:
        remaining = count
        while remaining:
            size = min(stride, remaining)
            pending = size
            peak = 0
            while pending:
                chunk = source.read(min(pending, 32768) * 2)
                if not chunk:
                    raise InvalidMedia("Truncated PCM")
                samples = array.array("h")
                samples.frombytes(chunk)
                if os.sys.byteorder != "little":
                    samples.byteswap()
                peak = max(peak, max(abs(s) for s in samples))
                pending -= len(samples)
            result.append(round(peak / 32768, 4))
            remaining -= size
    return result
