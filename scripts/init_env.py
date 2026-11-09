"""Create a private local development configuration without overwriting user values."""

import secrets
from pathlib import Path

root = Path(__file__).resolve().parents[1]
p = root / ".env"
with p.open("x") as output:
    p.chmod(0o600)
    output.write("DJANGO_SETTINGS_MODULE=nocta.settings.development\n")
    output.write("DJANGO_SECRET_KEY=" + secrets.token_urlsafe(64) + "\n")
    output.write(
        "POSTGRES_DB=nocta\nPOSTGRES_USER=nocta\nPOSTGRES_PASSWORD="
        + secrets.token_urlsafe(32)
        + "\n"
    )
    output.write("POSTGRES_HOST=127.0.0.1\nPOSTGRES_PORT=5432\n")
    output.write("DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1\n")
print("Created .env. Add explicit CORS origins if needed. Keep this file private.")
