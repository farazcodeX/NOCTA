import http.client
import json
import re
import secrets
import subprocess
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

BASE = "http://127.0.0.1:8000/api/v1/"


def call(path, data=None, token=None, method=None, headers=None):
    h = {"Content-Type": "application/json", **(headers or {})}
    if token:
        h["Authorization"] = "Bearer " + token
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(BASE + path, body, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            b = r.read()
            return (
                r.status,
                json.loads(b)
                if r.headers.get("Content-Type", "").startswith("application/json") and b
                else b,
                dict(r.headers),
            )
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers)


for _ in range(30):
    try:
        if call("health/")[0] == 200:
            break
    except (urllib.error.URLError, http.client.HTTPException, OSError):
        pass
    time.sleep(1)
else:
    raise RuntimeError("NOCTA did not become healthy within 30 seconds")
name = "smoke" + uuid.uuid4().hex[:10]
password = secrets.token_urlsafe(32)
email = name + "@example.com"
assert call("auth/register/", {"username": name, "email": email, "password": password})[0] == 201
assert call("auth/verification/", {"email": email})[0] == 202
logs = subprocess.check_output(["docker", "compose", "logs", "--no-color", "web"]).decode()
tokens = re.findall(r"Use this one-time token with the NOCTA API: ([A-Za-z0-9_-]+)", logs)
assert tokens
assert call("auth/verification/confirm/", {"token": tokens[-1]})[0] == 204
status, pair, _ = call("auth/login/", {"username": name, "password": password})
assert status == 200
access = pair["access"]
status, track, _ = call(
    "tracks/",
    {"title": "NOCTA HTTP smoke test", "visibility": "public", "status": "draft"},
    access,
)
assert status == 201
path = "tracks/" + track["id"] + "/"
file = Path("/tmp/nocta-smoke.wav")
subprocess.run(
    [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-f",
        "lavfi",
        "-i",
        "sine=frequency=440:duration=0.5",
        "-y",
        str(file),
    ],
    check=True,
)
boundary = uuid.uuid4().hex
body = (
    (
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="tone.wav"\r\nContent-Type: audio/wav\r\n\r\n'
    ).encode()
    + file.read_bytes()
    + f"\r\n--{boundary}--\r\n".encode()
)
req = urllib.request.Request(
    BASE + path + "audio/",
    body,
    headers={
        "Content-Type": "multipart/form-data; boundary=" + boundary,
        "Authorization": "Bearer " + access,
    },
)
with urllib.request.urlopen(req, timeout=30) as r:
    assert r.status == 202
for _ in range(30):
    status, asset, _ = call(path + "audio/", token=access)
    if status == 200 and asset["state"] == "ready":
        break
    time.sleep(1)
else:
    raise RuntimeError("Worker did not produce ready audio")
assert call(path, {"status": "published"}, access, "PATCH")[0] == 200
status, body, headers = call(path + "stream/", headers={"Range": "bytes=0-99"})
assert status == 206 and len(body) == 100 and headers["Content-Range"].startswith("bytes 0-99/")
assert call(path + "waveform/")[1]["peaks"]
assert call(path, {"visibility": "private"}, access, "PATCH")[0] == 200
assert call(path + "stream/")[0] == 404
status, ticket, _ = call(path + "playback-ticket/", token=access, method="POST")
assert status == 200
status, body, _ = call(ticket["url"].removeprefix("/api/v1/"), headers={"Range": "bytes=0-9"})
assert status == 206 and len(body) == 10
assert call(path, token=access, method="DELETE")[0] == 204
assert call("auth/deactivate/", {"password": password}, access)[0] == 204
print(
    "HTTP smoke passed: registration -> email verification -> JWT -> track -> multipart upload -> background processing -> waveform -> 206 range -> private 404 -> scoped playback ticket -> delete -> deactivate"
)
