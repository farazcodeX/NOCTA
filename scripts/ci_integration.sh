#!/usr/bin/env bash
set -euo pipefail
: "${NOCTA_POSTGRES_CONTAINER:?Set the disposable PostgreSQL service container ID}"
NOCTA_CI_IMAGE="${NOCTA_CI_IMAGE:-nocta-ci}"
NOCTA_REPOSITORY_ROOT="$(pwd -P)"
NOCTA_DOCKER_CLI="$(command -v docker)"
NOCTA_SOCKET_GID="$(stat -c %g /var/run/docker.sock)"
mkdir -p var
security=(--security-opt no-new-privileges:true --security-opt "seccomp=$NOCTA_REPOSITORY_ROOT/deploy/media-worker-seccomp.json")
if [[ -n "${NOCTA_APPARMOR_PROFILE:-}" ]]; then
  security+=(--security-opt "apparmor=$NOCTA_APPARMOR_PROFILE")
fi
common=(--rm --read-only --tmpfs /tmp:mode=1777,size=512m --cap-drop ALL "${security[@]}" --memory 1g --cpus 2 --network "container:$NOCTA_POSTGRES_CONTAINER" --env-file .env -e PYTHONPATH=/opt/test-deps -e POSTGRES_HOST=127.0.0.1 -e POSTGRES_PORT=5432 --mount "type=bind,src=$NOCTA_REPOSITORY_ROOT/.venv/lib/python3.12/site-packages,dst=/opt/test-deps,readonly")
docker run "${common[@]}" --tmpfs /app/var:uid=1000,gid=1000,mode=0700 -e DJANGO_SETTINGS_MODULE=nocta.settings.test --entrypoint /bin/sh "$NOCTA_CI_IMAGE" -ec 'python scripts/verify_decoder_runtime.py; python -m pytest --ds=nocta.settings.test -q -p no:cacheprovider'
# This verification-only harness has Docker control-plane access. Never mount the
# socket in production web/worker containers. Host paths preserve sibling mounts.
docker run "${common[@]}" --user "$(id -u):$(id -g)" --group-add "$NOCTA_SOCKET_GID" --mount "type=bind,src=/var/run/docker.sock,dst=/var/run/docker.sock" --mount "type=bind,src=$NOCTA_DOCKER_CLI,dst=/usr/local/bin/docker,readonly" --mount "type=bind,src=$NOCTA_REPOSITORY_ROOT/var,dst=/app/var" -e "NOCTA_POSTGRES_CONTAINER=$NOCTA_POSTGRES_CONTAINER" -e "NOCTA_DOCKER_HOST_ROOT=$NOCTA_REPOSITORY_ROOT" -e "NOCTA_TEST_NETWORK_CONTAINER=$NOCTA_POSTGRES_CONTAINER" --entrypoint /bin/sh "$NOCTA_CI_IMAGE" -ec 'python scripts/verify_recovery.py; python scripts/verify_media_http.py --tls; python scripts/verify_performance.py --output /app/var/ci-performance.json --plans /app/var/ci-query-plans.json'
