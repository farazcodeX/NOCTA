"""Operational probes; these do not depend on user tokens or throttle caches."""

import logging
import os

from django.conf import settings
from django.db import DatabaseError, connection
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
    throttle_classes,
)
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

logger = logging.getLogger(__name__)
probe_response = inline_serializer(
    name="Health", fields={"service": serializers.CharField(), "status": serializers.CharField()}
)


def database_available():
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            return cursor.fetchone() == (1,)
    except DatabaseError:
        logger.warning("database_probe_failed")
        return False


def result(available):
    response = Response(
        {"service": "NOCTA", "status": "ok" if available else "unavailable"},
        status=200 if available else 503,
    )
    response["Cache-Control"] = "no-store"
    return response


@extend_schema(responses={200: probe_response, 503: probe_response}, tags=["Operations"])
@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([])
def health(request):
    # Preserve the existing successful response and database-check semantics.
    return result(database_available())


@extend_schema(responses={200: probe_response}, tags=["Operations"])
@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([])
def live(request):
    return result(True)


@extend_schema(responses={200: probe_response, 503: probe_response}, tags=["Operations"])
@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([])
def ready(request):
    # Do not create directories or files in a probe. Startup provisions media.
    root = settings.MEDIA_ROOT
    storage_available = root.is_dir() and os.access(root, os.R_OK | os.W_OK | os.X_OK)
    return result(database_available() and storage_available)
