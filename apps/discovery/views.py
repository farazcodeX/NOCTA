from math import isfinite

from django.db import connection
from django.db.models import F, Q, Case, When, Value, IntegerField, Exists, OuterRef
from django.shortcuts import get_object_or_404
from drf_spectacular.openapi import AutoSchema
from nocta.media_urls import image_url
from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiResponse
from rest_framework import generics, serializers, permissions
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from apps.catalog.serializers import TrackSerializer
from . import queries, events
from .models import PlaybackSession


class FiniteDurationField(serializers.FloatField):
    def to_internal_value(self, data):
        value = super().to_internal_value(data)
        if not isfinite(value):
            raise serializers.ValidationError("Use a finite duration in seconds.")
        return value


class SearchParams(serializers.Serializer):
    q = serializers.CharField(required=False, allow_blank=True, max_length=200, default="")
    type = serializers.ChoiceField(
        choices=["all", "track", "artist", "profile", "playlist"], default="all"
    )
    ordering = serializers.ChoiceField(
        choices=["relevance", "recent", "oldest", "popular", "trending"], default="relevance"
    )
    genre = serializers.CharField(required=False, max_length=80)
    tag = serializers.CharField(required=False, max_length=40)
    artist = serializers.UUIDField(required=False)
    creator = serializers.UUIDField(required=False)
    published_after = serializers.DateTimeField(required=False)
    published_before = serializers.DateTimeField(required=False)
    duration_min = FiniteDurationField(required=False, min_value=0, max_value=3600)
    duration_max = FiniteDurationField(required=False, min_value=0, max_value=3600)
    title = serializers.CharField(required=False, max_length=200)


class ResultSerializer(serializers.Serializer):
    image_url = serializers.SerializerMethodField()

    def get_image_url(self, obj) -> str | None:
        return image_url(obj["kind"], obj["image_identity"], obj["image_reference"])

    entity_id = serializers.CharField()
    label = serializers.CharField()
    byline = serializers.CharField(read_only=True)
    summary = serializers.CharField()
    kind = serializers.CharField()
    sort_date = serializers.DateTimeField(allow_null=True)
    rank = serializers.FloatField()


class PublicBase(generics.GenericAPIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "discovery"
    filter_backends = []

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        return response

    def params(self):
        s = SearchParams(data=self.request.query_params)
        s.is_valid(raise_exception=True)
        return s.validated_data


class Search(PublicBase):
    serializer_class = ResultSerializer

    @extend_schema(
        parameters=[SearchParams],
        responses=ResultSerializer(many=True),
    )
    def get(self, request):
        params = self.params()
        text = queries.query_text(params["q"])
        kinds = ["track", "profile", "playlist"] if params["type"] == "all" else [params["type"]]
        qs = queries.unified(text, kinds, params) if text else []
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)


class BrowseParams(SearchParams):
    type = None
    creator = None
    ordering = None
    mode = serializers.ChoiceField(
        choices=["recent", "oldest", "popular", "trending", "related"], default="recent"
    )
    track = serializers.UUIDField(required=False, help_text="Required only for mode=related.")
    page = serializers.IntegerField(required=False, min_value=1, default=1)
    page_size = serializers.IntegerField(
        required=False,
        min_value=1,
        max_value=100,
        default=20,
        help_text="Page size; larger requests are capped at 100. Invalid/nonpositive values use 20.",
    )


class BrowseSchema(AutoSchema):
    def get_operation_id(self):
        # Preserve the established operation IDs while correcting the list response.
        return (
            "discovery_tracks_retrieve" if self.path.endswith("/tracks/") else "discovery_retrieve"
        )


class Browse(PublicBase):
    schema = BrowseSchema()
    serializer_class = TrackSerializer

    @extend_schema(
        parameters=[
            BrowseParams,
            OpenApiParameter("search", str, description="Compatibility alias when q is empty."),
        ],
        responses={
            200: TrackSerializer(many=True),
            404: OpenApiResponse(
                response={"$ref": "#/components/schemas/NoctaError"},
                description="Page or related seed unavailable",
            ),
        },
    )
    def get(self, request):
        params = self.params()
        qs = queries.filtered(queries.public_tracks(), params)
        mode = request.query_params.get("mode", "recent")
        if mode not in {"recent", "oldest", "popular", "trending", "related"}:
            raise serializers.ValidationError("Invalid discovery mode")
        text = queries.query_text(params["q"] or request.query_params.get("search", ""))
        if text:
            qs = queries.filtered(queries.search(text, "track"), params)
        if mode == "related":
            ident = serializers.UUIDField().run_validation(request.query_params.get("track"))
            seed = get_object_or_404(queries.public_tracks(), pk=ident)
            credits = seed.artists.filter(private=False, is_active=True).values("pk")
            matches = queries.public_profiles().filter(pk__in=credits, credits=OuterRef("pk"))
            qs = qs.exclude(pk=seed.pk).annotate(shared_artist=Exists(matches))
            genre = Q(genre=seed.genre) if seed.genre else Q(pk__isnull=True)
            tags = Q(pk__isnull=True)
            for tag in seed.tags:
                tags |= Q(tags__contains=[tag])
            qs = (
                qs.annotate(
                    related_score=Case(
                        When(genre, then=Value(3)), default=Value(0), output_field=IntegerField()
                    )
                    + Case(When(tags, then=Value(2)), default=Value(0), output_field=IntegerField())
                    + Case(
                        When(shared_artist=True, then=Value(4)),
                        default=Value(0),
                        output_field=IntegerField(),
                    )
                )
                .filter(related_score__gt=0)
                .order_by("-related_score", F("published_at").desc(nulls_last=True), "id")
            )
        elif mode in {"popular", "trending"}:
            qs = queries.popularity(qs, mode == "trending")
        else:
            qs = qs.order_by(
                F("published_at").asc(nulls_last=True)
                if mode == "oldest"
                else F("published_at").desc(nulls_last=True),
                "id",
            )
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)


class TaxonSerializer(serializers.Serializer):
    name = serializers.CharField()
    tracks = serializers.IntegerField()


class Taxonomy(PublicBase):
    serializer_class = TaxonSerializer

    @extend_schema(
        parameters=[
            OpenApiParameter("kind", str, enum=["genre", "tag"]),
            OpenApiParameter("q", str),
            OpenApiParameter("name", str),
        ],
        responses=TaxonSerializer(many=True),
    )
    def get(self, request):
        kind = request.query_params.get("kind", "genre")
        if kind not in {"genre", "tag"}:
            raise serializers.ValidationError("Invalid taxonomy kind")
        text = queries.query_text(request.query_params.get("q", ""))
        name = request.query_params.get("name", "")
        if len(name) > 80:
            raise serializers.ValidationError("Name too long")
        page = serializers.IntegerField(min_value=1, max_value=100000).run_validation(
            request.query_params.get("page", 1)
        )
        size = serializers.IntegerField(min_value=1, max_value=100).run_validation(
            request.query_params.get("page_size", 20)
        )
        sql, params = (
            queries.public_tracks().order_by().values("id", "genre", "tags").query.sql_with_params()
        )
        source = (
            "SELECT id, lower(normalize(trim(genre), NFKC)) AS name FROM eligible"
            if kind == "genre"
            else "SELECT id, lower(normalize(trim(t.name), NFKC)) AS name FROM eligible CROSS JOIN LATERAL jsonb_array_elements_text(tags) t(name)"
        )
        body = f"WITH eligible AS ({sql}), names AS ({source}) SELECT name, count(DISTINCT id) AS tracks FROM names WHERE name <> %s AND name LIKE %s"
        args = [
            *params,
            "",
            "%" + text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%",
        ]
        if name:
            body += " AND name=%s"
            args.append(queries.normalize(name))
        body += " GROUP BY name"
        with connection.cursor() as c:
            c.execute("SELECT count(*) FROM (" + body + ") x", args)
            count = c.fetchone()[0]
            c.execute(
                body + " ORDER BY tracks DESC,name LIMIT %s OFFSET %s",
                args + [size, (page - 1) * size],
            )
            rows = [{"name": r[0], "tracks": r[1]} for r in c.fetchall()]

        def link(n):
            p = request.query_params.copy()
            p["page"] = n
            return request.build_absolute_uri(request.path) + "?" + p.urlencode()

        return Response(
            {
                "count": count,
                "next": link(page + 1) if page * size < count else None,
                "previous": link(page - 1) if page > 1 else None,
                "results": rows,
            }
        )


class SessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlaybackSession
        fields = ["id", "track", "expires_at", "completed"]
        read_only_fields = fields


class CompletionSerializer(serializers.Serializer):
    seconds = serializers.FloatField(min_value=0, max_value=3602)


class CreditSerializer(serializers.Serializer):
    credited = serializers.BooleanField()


class StartSession(PublicBase):
    permission_classes = [permissions.IsAuthenticated]
    throttle_scope = "playback_event"
    serializer_class = SessionSerializer

    @extend_schema(request=None, responses={201: SessionSerializer})
    def post(self, request, pk):
        return Response(
            self.get_serializer(events.start(request.user, request.auth, pk)).data, status=201
        )


class CompleteSession(StartSession):
    @extend_schema(request=CompletionSerializer, responses=CreditSerializer)
    def post(self, request, pk):
        payload = CompletionSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        return Response(
            {
                "credited": events.complete(
                    request.user, request.auth, pk, payload.validated_data["seconds"]
                )
            }
        )
