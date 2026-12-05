# syntax=docker/dockerfile:1
FROM python:3.12-slim-trixie@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg bubblewrap util-linux openssl && rm -rf /var/lib/apt/lists/*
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
CMD ["gunicorn", "-c", "deploy/gunicorn.conf.py", "nocta.wsgi:application"]

# The isolation regression executes a system interpreter inside the decoder jail.
FROM runtime AS ci
USER root
RUN apt-get update && apt-get install -y --no-install-recommends python3-minimal time && rm -rf /var/lib/apt/lists/*
USER nocta

FROM runtime AS production
USER root
RUN ln /usr/local/bin/python3.12 /usr/local/bin/nocta-decoder-python
USER nocta
