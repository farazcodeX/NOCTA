# syntax=docker/dockerfile:1
FROM python:3.12-slim-bookworm AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg bubblewrap util-linux && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=secret,id=proxy_ca \
    if [ -f /run/secrets/proxy_ca ]; then \
      PIP_CERT=/run/secrets/proxy_ca pip install --no-cache-dir --require-hashes -r requirements.txt; \
    else pip install --no-cache-dir --require-hashes -r requirements.txt; fi
RUN useradd --uid 1000 --create-home nocta && mkdir -p /app/var/media /app/var/static && chown -R nocta:nocta /app
COPY --chown=nocta:nocta . .
USER nocta
EXPOSE 8000
CMD ["gunicorn", "nocta.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--timeout", "60"]

# The isolation regression executes a system interpreter inside the decoder jail.
FROM runtime AS ci
USER root
RUN apt-get update && apt-get install -y --no-install-recommends python3-minimal && rm -rf /var/lib/apt/lists/*
USER nocta

FROM runtime AS production
