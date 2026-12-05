"""Trusted launcher bound read-only into the production decoder namespace."""

import os
import sys


def redirect(name, descriptor):
    if not name.startswith(".decoder-") or "/" in name:
        raise ValueError("Invalid decoder spool name")
    fd = os.open("/work/output/" + name, os.O_WRONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        if fd == descriptor:
            os.set_inheritable(fd, True)
        else:
            os.dup2(fd, descriptor)
    finally:
        if fd != descriptor:
            os.close(fd)


def main():
    try:
        with open("/proc/self/attr/current", encoding="ascii") as label:
            profiles, mode = label.read(128).rstrip("\x00\n").rsplit(" ", 1)
        enforcing = mode == "(enforce)" and sorted(profiles.split("//&")) == [
            "nocta-media-decoder",
            "nocta-media-worker",
        ]
        binary = sys.argv[3]
        if enforcing and binary in {"/work/bin/ffmpeg", "/work/bin/ffprobe"}:
            redirect(sys.argv[1], 1)
            redirect(sys.argv[2], 2)
            os.execv(binary, sys.argv[3:])
    except (OSError, IndexError, ValueError):
        pass
    sys.stderr.write("decoder confinement unavailable\n")
    return 126


if __name__ == "__main__":
    raise SystemExit(main())
