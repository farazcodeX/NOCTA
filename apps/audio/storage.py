"""Private local backend. Keys are opaque; decoder workspaces are separate."""

import hashlib
import os
import stat
import tempfile
from contextlib import contextmanager
from pathlib import Path, PurePosixPath

from django.conf import settings


class LocalPrivateStorage:
    def __init__(self, create=True):
        self.root = Path(settings.MEDIA_ROOT)
        if self.root.is_symlink():
            raise ValueError("Unsafe media root")
        if create:
            self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
            for name in ("originals", "playback", "staging", "work"):
                self.path(name + "/placeholder").parent.mkdir(mode=0o700, exist_ok=True)

    def path(self, key):
        parts = PurePosixPath(key).parts
        if not parts or key.startswith("/") or any(p in {"..", "."} for p in parts) or "\\" in key:
            raise ValueError("Invalid storage key")
        result = self.root
        for part in parts:
            result = result / part
            if result.is_symlink():
                raise ValueError("Unsafe storage link")
        if self.root.resolve() not in result.resolve().parents:
            raise ValueError("Invalid storage key")
        return result

    def parent(self, key):
        path = self.path(key)
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        return self.path(key)

    def open(self, key):
        # Walk with directory descriptors so a symlink swap cannot redirect open.
        parts = PurePosixPath(key).parts
        self.path(key)
        fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            for part in parts[:-1]:
                child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                os.close(fd)
                fd = child
            file_fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW, dir_fd=fd)
            if not stat.S_ISREG(os.fstat(file_fd).st_mode):
                os.close(file_fd)
                raise ValueError("Not a regular media file")
            return os.fdopen(file_fd, "rb")
        finally:
            os.close(fd)

    def write(self, key, chunks, limit):
        target = self.parent(key)
        fd, temporary = tempfile.mkstemp(prefix=".part-", dir=target.parent)
        count = 0
        digest = hashlib.sha256()
        signature = b""
        try:
            with os.fdopen(fd, "wb") as output:
                for chunk in chunks:
                    count += len(chunk)
                    if count > limit:
                        raise ValueError("Upload exceeds declared or configured size")
                    signature = (signature + chunk[:16])[:16]
                    digest.update(chunk)
                    output.write(chunk)
                output.flush()
                os.fsync(output.fileno())
            if not count:
                raise ValueError("Empty audio file")
            os.replace(temporary, target)
            return count, digest.hexdigest(), signature
        finally:
            Path(temporary).unlink(missing_ok=True)

    def promote(self, source, target):
        dest = self.parent(target)
        if not dest.exists():
            os.replace(self.path(source), dest)
        return dest

    def put_file(self, key, path):
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as source:
            info = os.fstat(source.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError("Unsafe media input")
            return self.write(
                key, iter(lambda: source.read(65536), b""), settings.NOCTA_MEDIA_SCRATCH
            )

    def delete(self, key):
        self.path(key).unlink(missing_ok=True)

    @contextmanager
    def source(self, key):
        with self.open(key):
            yield self.path(key)

    @contextmanager
    def workspace(self):
        root = self.parent("work/placeholder").parent
        with tempfile.TemporaryDirectory(prefix="decode-", dir=root) as directory:
            yield Path(directory)

    def checksum(self, key):
        digest = hashlib.sha256()
        with self.open(key) as source:
            for chunk in iter(lambda: source.read(65536), b""):
                digest.update(chunk)
        return digest.hexdigest()


def storage(create=True):
    return LocalPrivateStorage(create=create)
