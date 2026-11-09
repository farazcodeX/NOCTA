"""Generic JSON errors outside DRF views, without exposing exception details."""

from django.http import JsonResponse
from django.views import defaults


def error_response(code, message, status):
    return JsonResponse({"error": {"code": code, "message": message, "details": {}}}, status=status)


def bad_request(request, exception):
    if request.path.startswith("/api/"):
        return error_response("bad_request", "Invalid request", 400)
    return defaults.bad_request(request, exception)


def permission_denied(request, exception):
    if request.path.startswith("/api/"):
        return error_response("permission_denied", "Permission denied", 403)
    return defaults.permission_denied(request, exception)


def not_found(request, exception):
    if request.path.startswith("/api/"):
        return error_response("not_found", "Resource not found", 404)
    return defaults.page_not_found(request, exception)


def server_error(request):
    if request.path.startswith("/api/"):
        return error_response("server_error", "Request failed", 500)
    return defaults.server_error(request)
