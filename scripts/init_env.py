"""Create private local configuration; repeated calls preserve existing values."""

import os
import secrets
from pathlib import Path


def create_env(path):
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return False
    with os.fdopen(fd, "w") as output:
        output.write("DJANGO_SETTINGS_MODULE=nocta.settings.development\n")
        output.write("DJANGO_SECRET_KEY=" + secrets.token_urlsafe(64) + "\n")
        output.write(
            "POSTGRES_DB=nocta\nPOSTGRES_USER=nocta\nPOSTGRES_PASSWORD="
            + secrets.token_urlsafe(32)
            + "\n"
        )
        output.write("POSTGRES_HOST=127.0.0.1\nPOSTGRES_PORT=5432\n")
        output.write("DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1\n")
    return True


if __name__ == "__main__":
    created = create_env(Path(__file__).resolve().parents[1] / ".env")
    print("Created private .env." if created else "Preserved existing .env.")
