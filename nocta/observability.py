"""Request correlation and useful metadata without logging credential-bearing URLs."""

import json
import logging
import time
import uuid
from datetime import datetime, timezone

logger = logging.getLogger("nocta.request")


class SafeJSONFormatter(logging.Formatter):
    def format(self, record):
        # Do not serialize record.msg/args/request/exc_info: framework error and
        # server access records can contain secrets, bodies and full query strings.
        payload = {
            "time": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "event": "http_request" if record.name == "nocta.request" else "application_log",
        }
        if record.name == "nocta.media.cleanup" and record.msg == "media_cleanup_failed":
            payload["event"] = "media_cleanup_failed"
            failed_deletions = getattr(record, "failed_deletions", None)
            if type(failed_deletions) is int and failed_deletions > 0:
                payload["failed_deletions"] = failed_deletions
        if (
            record.name == "apps.audio.management.commands.process_audio"
            and record.msg == "media_worker_unavailable"
        ):
            payload["event"] = "media_worker_unavailable"
        if record.name == "nocta.account.security" and record.msg in (
            "login_succeeded",
            "login_rejected",
            "password_reset_completed",
            "verification_completed",
        ):
            payload["event"] = record.msg
        for field in ("request_id", "method", "status_code", "duration_ms", "operation"):
            if hasattr(record, field):
                payload[field] = getattr(record, field)
        if record.exc_info and record.exc_info[0]:
            payload["exception_type"] = record.exc_info[0].__name__
        return json.dumps(payload)


class RequestLoggingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Generate rather than trust an incoming correlation header.
        request.request_id = uuid.uuid4().hex
        started = time.perf_counter()
        response = self.get_response(request)
        response["X-Request-ID"] = request.request_id
        status = response.status_code
        logger.log(
            logging.ERROR if status >= 500 else logging.INFO,
            "http_request",
            extra={
                "request_id": request.request_id,
                "operation": getattr(
                    getattr(request, "resolver_match", None), "view_name", "unmatched"
                ),
                "method": request.method,
                "status_code": status,
                "duration_ms": round((time.perf_counter() - started) * 1000, 2),
            },
        )
        return response
