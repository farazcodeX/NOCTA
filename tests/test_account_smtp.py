"""Account delivery through a real, disposable STARTTLS SMTP receiver."""

import base64
import hashlib
import re
import socketserver
import ssl
import subprocess
from collections import deque
from datetime import timedelta
from email import policy
from email.parser import BytesParser
from threading import Thread

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import AccountChallenge, AccountEmailDelivery, User

pytestmark = pytest.mark.django_db(transaction=True)


class LoopbackSMTP(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(5)
        self.wfile.write(b"220 loopback SMTP\r\n")
        while line := self.rfile.readline():
            command = line.split(maxsplit=1)[0].upper()
            if command == b"EHLO":
                self.wfile.write(b"250-loopback\r\n250 STARTTLS\r\n")
            elif command == b"STARTTLS":
                self.wfile.write(b"220 Start TLS\r\n")
                with self.server.tls.wrap_socket(self.connection, server_side=True) as secure:
                    self.rfile.close()
                    self.rfile = secure.makefile("rb")
                    with secure.makefile("wb", buffering=0) as writer:
                        self.wfile = writer
                        self.exchange()
                return
            elif command == b"QUIT":
                self.wfile.write(b"221 Bye\r\n")
                return
            else:
                self.wfile.write(b"530 TLS required\r\n")

    def exchange(self):
        authenticated = False
        while line := self.rfile.readline():
            command, _, value = line.rstrip(b"\r\n").partition(b" ")
            command = command.upper()
            if command == b"EHLO":
                self.wfile.write(b"250-loopback\r\n250 AUTH PLAIN\r\n")
            elif command == b"AUTH":
                authenticated = value == self.server.auth
                self.wfile.write(b"235 Authenticated\r\n" if authenticated else b"535 Rejected\r\n")
            elif command == b"QUIT":
                self.wfile.write(b"221 Bye\r\n")
                return
            elif not authenticated:
                self.wfile.write(b"530 Authentication required\r\n")
            elif command in {b"MAIL", b"RCPT", b"RSET"}:
                self.wfile.write(b"250 Accepted\r\n")
            elif command == b"DATA":
                self.wfile.write(b"354 Message data\r\n")
                body = []
                while data := self.rfile.readline():
                    if data == b".\r\n":
                        self.server.attempts.append(
                            BytesParser(policy=policy.default).parsebytes(b"".join(body))
                        )
                        status = self.server.results.popleft() if self.server.results else b"250"
                        self.wfile.write(status + b" synthetic reply\r\n")
                        break
                    body.append(data[1:] if data.startswith(b"..") else data)
            else:
                self.wfile.write(b"500 Unsupported command\r\n")


@pytest.fixture
def loopback_smtp(tmp_path, settings, monkeypatch):
    cert, key = tmp_path / "smtp.pem", tmp_path / "smtp.key"
    subprocess.run(
        [
            "openssl",
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-days",
            "1",
            "-subj",
            "/CN=localhost",
            "-addext",
            "subjectAltName=IP:127.0.0.1",
            "-keyout",
            str(key),
            "-out",
            str(cert),
        ],
        check=True,
        capture_output=True,
    )
    monkeypatch.setenv("SSL_CERT_FILE", str(cert))
    settings.EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    settings.EMAIL_HOST = "127.0.0.1"
    settings.EMAIL_HOST_USER = "local-sender"
    settings.EMAIL_HOST_PASSWORD = "synthetic-smtp-secret"
    settings.EMAIL_USE_TLS = True
    settings.EMAIL_TIMEOUT = 5
    settings.DEFAULT_FROM_EMAIL = "sender@example.test"
    with socketserver.TCPServer(("127.0.0.1", 0), LoopbackSMTP) as server:
        server.tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        server.tls.load_cert_chain(cert, key)
        server.auth = b"PLAIN " + base64.b64encode(
            b"\0"
            + settings.EMAIL_HOST_USER.encode()
            + b"\0"
            + settings.EMAIL_HOST_PASSWORD.encode()
        )
        server.attempts = []
        server.results = deque()
        settings.EMAIL_PORT = server.server_address[1]
        receiver = Thread(target=server.serve_forever)
        receiver.start()
        try:
            yield server
        finally:
            server.shutdown()
            receiver.join()


def test_starttls_delivery_retry_and_one_time_account_transitions(loopback_smtp, caplog, settings):
    client = APIClient()
    email = "smtp-listener@example.test"
    secret = "Music-room-9377!local"
    auth = "/api/v1/auth/"
    assert (
        client.post(
            auth + "register/", {"username": "smtp_listener", "email": email, "password": secret}
        ).status_code
        == 201
    )
    user = User.objects.get(email=email)
    assert not user.verified

    assert client.post(auth + "verification/resend/", {"email": email}).status_code == 202
    row = AccountEmailDelivery.objects.get(challenge__user=user)
    assert row.state == "pending" and not loopback_smtp.attempts
    loopback_smtp.results.append(b"451")
    call_command("process_email", once=True)
    row.refresh_from_db()
    assert (row.state, row.attempts, row.retries, row.last_failure) == (
        "pending",
        1,
        1,
        "smtp_temporary",
    )
    call_command("process_email", once=True)
    assert len(loopback_smtp.attempts) == 1
    AccountEmailDelivery.objects.filter(pk=row.pk).update(
        available_at=timezone.now() - timedelta(seconds=1)
    )
    call_command("process_email", once=True)
    row.refresh_from_db()
    rejected, received = loopback_smtp.attempts
    assert (row.state, row.attempts) == ("sent", 2)
    assert rejected["Message-ID"] == received["Message-ID"]
    verify_token = re.search(r"[A-Za-z0-9_-]{64}\b", received.get_content()).group()
    assert received["To"] == email and "Verify your email" in received["Subject"]
    assert hashlib.sha256(verify_token.encode()).hexdigest() == row.challenge.digest
    verify = auth + "verification/confirm/"
    assert client.post(verify, {"token": verify_token}).status_code == 204
    user.refresh_from_db()
    assert user.verified and client.post(verify, {"token": verify_token}).status_code == 400

    assert client.post(auth + "password-reset/", {"email": email}).status_code == 202
    call_command("process_email", once=True)
    reset_message = loopback_smtp.attempts[-1]
    reset_token = re.search(r"[A-Za-z0-9_-]{64}\b", reset_message.get_content()).group()
    assert reset_message["To"] == email and "Reset your password" in reset_message["Subject"]
    reset = auth + "password-reset/confirm/"
    assert (
        client.post(reset, {"token": reset_token, "password": "Replacement-4527!local"}).status_code
        == 204
    )
    assert client.post(reset, {"token": reset_token, "password": secret}).status_code == 400
    assert AccountChallenge.objects.filter(user=user, consumed=True).count() == 2
    assert AccountEmailDelivery.objects.filter(challenge__user=user, state="sent").count() == 2
    for private in (verify_token, reset_token, email, settings.EMAIL_HOST_PASSWORD):
        assert private not in caplog.text


def test_untrusted_starttls_certificate_fails_before_message_handoff(
    loopback_smtp, monkeypatch, caplog
):
    monkeypatch.delenv("SSL_CERT_FILE")
    client = APIClient()
    email = "smtp-untrusted@example.test"
    user = User.objects.create_user(username="smtp_untrusted", email=email)
    assert client.post("/api/v1/auth/verification/", {"email": email}).status_code == 202
    call_command("process_email", once=True)
    row = AccountEmailDelivery.objects.get(challenge__user=user)
    assert (row.state, row.attempts, row.last_failure) == ("failed", 1, "backend_configuration")
    assert row.challenge.consumed
    assert not loopback_smtp.attempts
    assert email not in caplog.text
