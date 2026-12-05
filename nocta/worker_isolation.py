"""Names and exact enforce-mode label checks for the production media boundary."""

from pathlib import Path

WORKER_PROFILE = "nocta-media-worker"
DECODER_PROFILE = "nocta-media-decoder"
CURRENT_LABEL = Path("/proc/self/attr/current")


def enforcing(profile):
    try:
        return CURRENT_LABEL.read_text().rstrip("\x00\n") == f"{profile} (enforce)"
    except (OSError, UnicodeError):
        return False
