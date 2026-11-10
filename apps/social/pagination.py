from django.core import signing
from django.db.models import Q
from django.utils.dateparse import parse_datetime
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from nocta.api import Pagination
import uuid


class FeedPagination(Pagination):
    """Keep the original page envelope; opt into signed tuple-key cursors."""

    def get_schema_operation_parameters(self, view):
        return super().get_schema_operation_parameters(view) + [
            {
                "name": "pagination",
                "in": "query",
                "required": False,
                "schema": {"type": "string", "enum": ["cursor"]},
            },
            {"name": "cursor", "in": "query", "required": False, "schema": {"type": "string"}},
        ]

    def get_paginated_response_schema(self, schema):
        result = super().get_paginated_response_schema(schema)
        result["properties"]["count"]["nullable"] = True
        return result

    def paginate_queryset(self, queryset, request, view=None):
        self.keyset = (
            request.query_params.get("pagination") == "cursor" or "cursor" in request.query_params
        )
        if not self.keyset:
            return super().paginate_queryset(queryset, request, view)
        self.request = request
        self.size = self.get_page_size(request)
        cursor = request.query_params.get("cursor")
        if cursor:
            try:
                if len(cursor) > 2048:
                    raise ValueError()
                data = signing.loads(cursor, salt="nocta.social.feed", max_age=86400)
                if data["user"] != str(request.user.pk) or data.get("path") != request.path:
                    raise ValueError()
                timestamp = parse_datetime(data["time"])
                pk = uuid.UUID(data["id"])
                if timestamp is None:
                    raise ValueError()
                queryset = queryset.filter(
                    Q(created_at__lt=timestamp) | Q(created_at=timestamp, pk__lt=pk)
                )
            except (signing.BadSignature, ValueError, KeyError, TypeError):
                raise ValidationError("Invalid feed cursor") from None
        result = list(queryset.order_by("-created_at", "-id")[: self.size + 1])
        self.more = len(result) > self.size
        return result[: self.size]

    def get_paginated_response(self, data):
        if not self.keyset:
            return super().get_paginated_response(data)
        next_url = None
        if self.more and data:
            last = data[-1]
            token = signing.dumps(
                {
                    "user": str(self.request.user.pk),
                    "path": self.request.path,
                    "time": last["created_at"],
                    "id": str(last["id"]),
                },
                salt="nocta.social.feed",
            )
            params = self.request.query_params.copy()
            params["cursor"] = token
            next_url = self.request.build_absolute_uri(self.request.path) + "?" + params.urlencode()
        return Response({"count": None, "next": next_url, "previous": None, "results": data})
