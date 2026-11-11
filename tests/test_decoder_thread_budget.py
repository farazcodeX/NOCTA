"""Real wide-CPU FFmpeg filtering must fit the unchanged sandbox memory budget."""

import subprocess
from apps.audio.decoder import run


def test_wide_cpu_filtering_under_existing_address_space_limit(tmp_path, settings):
    settings.NOCTA_MEDIA_MEMORY = 536870912
    settings.NOCTA_MEDIA_SCRATCH = 268435456
    source = tmp_path / "synthetic.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-filter_threads",
            "1",
            "-f",
            "lavfi",
            "-i",
            "sine=duration=0.3",
            "-threads",
            "1",
            str(source),
        ],
        check=True,
        capture_output=True,
    )
    run(
        "ffmpeg",
        [
            "-v",
            "error",
            "-cpucount",
            "64",
            "-i",
            "/work/input",
            "-threads",
            "1",
            "-ac",
            "1",
            "-ar",
            "8000",
            "-f",
            "s16le",
            "/work/output/waveform.pcm",
        ],
        source,
        tmp_path,
        timeout=20,
    )
    assert (tmp_path / "waveform.pcm").stat().st_size > 0
