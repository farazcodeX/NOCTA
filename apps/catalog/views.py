from django.contrib.auth import get_user_model
from django.db.models import Case, F, Prefetch, When, Window, prefetch_related_objects
from django.db.models.functions import RowNumber
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import generics, permissions, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.filters import OrderingFilter
from rest_framework.response import Response

from apps.discovery.queries import public_profiles

from . import services
from .filters import PlaylistFilter, TrackFilter
from .models import PlaylistItem
from .policy import artist_prefetch, playlists_for, require_owner, tracks_for
from .serializers import (
    CollaboratorSerializer,
    ItemEditSerializer,
    ItemMutationSerializer,
    PlaylistItemSerializer,
    PlaylistMemberSerializer,
    PlaylistSerializer,
    PublicationSerializer,
    TrackSerializer,
)
from .services import Conflict  # noqa: F401 -- retain existing import compatibility

revision_response = inline_serializer(
    name="PlaylistRevision", fields={"revision": serializers.IntegerField()}
)


class CatalogResponseMixin:
    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        return response


class TrackViewSet(CatalogResponseMixin, viewsets.ModelViewSet):
    serializer_class = TrackSerializer
    search_fields = ["title", "description", "owner__username"]
    ordering_fields = ["created_at", "title", "published_at"]
    filterset_class = TrackFilter

    def get_queryset(self):
        qs = tracks_for(self.request.user).order_by("-created_at", "id")
        tag = self.request.query_params.get("tag")
        if tag:
            qs = qs.filter(tags__contains=[tag.strip().lower()])
        return qs

    def perform_create(self, serializer):
        services.create_track(self.request.user, serializer)
        prefetch_related_objects([serializer.instance], artist_prefetch())

    def perform_update(self, serializer):
        services.update_track(self.request.user, serializer.instance.pk, serializer)
        prefetch_related_objects([serializer.instance], artist_prefetch())

    def perform_destroy(self, instance):
        services.delete_track(self.request.user, instance.pk)

    @extend_schema(request=PublicationSerializer, responses=TrackSerializer)
    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def publication(self, request, pk=None):
        track = self.get_object()
        payload = PublicationSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        serializer = self.get_serializer(track, data=payload.validated_data, partial=True)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return Response(serializer.data)


class PlaylistViewSet(CatalogResponseMixin, viewsets.ModelViewSet):
    serializer_class = PlaylistSerializer
    search_fields = ["title", "description"]
    ordering_fields = ["created_at", "title"]
    filterset_class = PlaylistFilter

    def get_queryset(self):
        if getattr(self, "action", None) in {"items", "collaborators"}:
            return playlists_for(self.request.user).order_by("-created_at", "id")
        return (
            playlists_for(self.request.user)
            .prefetch_related(
                Prefetch(
                    "items",
                    queryset=PlaylistItem.objects.filter(
                        track__in=tracks_for(self.request.user)
                    ).order_by("position"),
                    to_attr="visible_items",
                )
            )
            .order_by("-created_at", "id")
        )

    def perform_create(self, serializer):
        services.create_playlist(self.request.user, serializer)

    def perform_update(self, serializer):
        services.update_playlist(self.request.user, serializer.instance.pk, serializer)
        prefetch_related_objects(
            [serializer.instance],
            Prefetch(
                "items",
                queryset=PlaylistItem.objects.filter(
                    track__in=tracks_for(self.request.user)
                ).order_by("position"),
                to_attr="visible_items",
            ),
        )

    def perform_destroy(self, instance):
        services.delete_playlist(self.request.user, instance.pk)

    def get_serializer_class(self):
        if getattr(self, "action", None) == "items":
            return {"GET": PlaylistItemSerializer, "PUT": ItemMutationSerializer}.get(
                self.request.method, ItemEditSerializer
            )
        return super().get_serializer_class()

    @extend_schema(methods=["GET"], responses=PlaylistItemSerializer(many=True))
    @extend_schema(methods=["PUT", "POST", "PATCH", "DELETE"], responses={200: revision_response})
    @extend_schema(
        methods=["DELETE"],
        description="Remove a track. Send the track UUID and current playlist revision in the body.",
    )
    @action(detail=True, methods=["get", "put", "post", "patch", "delete"])
    def items(self, request, pk=None):
        playlist = self.get_object()
        if request.method == "GET":
            qs = (
                playlist.items.filter(track__in=tracks_for(request.user))
                .select_related("track")
                .annotate(visible_position=Window(RowNumber(), order_by=F("position").asc()) - 1)
                .order_by("position")
            )
            page = self.paginate_queryset(qs)
            return self.get_paginated_response(self.get_serializer(page, many=True).data)
        # Default IsAuthenticatedOrReadOnly protects all write methods.
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        revision = services.edit_items(
            request.user, playlist.pk, serializer.validated_data, request.method
        )
        return Response({"revision": revision})

    @extend_schema(
        methods=["GET"],
        operation_id="playlists_collaborators_list",
        responses=PlaylistMemberSerializer(many=True),
        filters=False,
    )
    @extend_schema(methods=["PUT", "DELETE"], responses={204: None})
    @extend_schema(
        methods=["DELETE"],
        description="Remove a collaborator. Send the collaborator's user UUID in the body.",
    )
    @action(
        detail=True,
        methods=["get", "put", "delete"],
        serializer_class=CollaboratorSerializer,
        permission_classes=[permissions.IsAuthenticated],
    )
    def collaborators(self, request, pk=None):
        playlist = self.get_object()
        if request.method == "GET":
            require_owner(request.user, playlist)
            members = playlist.collaborators.annotate(
                public_username=Case(
                    When(pk__in=public_profiles().values("pk"), then=F("username"))
                )
            ).order_by("id")
            page = self.paginate_queryset(members)
            return self.get_paginated_response(PlaylistMemberSerializer(page, many=True).data)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.change_collaborator(
            request.user,
            playlist.pk,
            serializer.validated_data["user"],
            remove=request.method == "DELETE",
        )
        return Response(status=204)


class OwnedTrackOrderingFilter(OrderingFilter):
    def get_ordering(self, request, queryset, view):
        ordering = super().get_ordering(request, queryset, view)
        if ordering and ordering[0] in {"created_at", "-created_at"}:
            return [*ordering, "id"]
        return ordering


class MyTracks(CatalogResponseMixin, generics.ListAPIView):
    serializer_class = TrackSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [
        OwnedTrackOrderingFilter if backend is OrderingFilter else backend
        for backend in generics.ListAPIView.filter_backends
    ]
    filterset_class = TrackFilter
    search_fields = TrackViewSet.search_fields
    ordering_fields = TrackViewSet.ordering_fields

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return tracks_for(self.request.user).none()
        return TrackViewSet.get_queryset(self).filter(owner=self.request.user)


class MyPlaylists(CatalogResponseMixin, generics.ListAPIView):
    serializer_class = PlaylistSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_class = PlaylistFilter
    search_fields = PlaylistViewSet.search_fields
    ordering_fields = PlaylistViewSet.ordering_fields

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return playlists_for(self.request.user).none()
        return PlaylistViewSet.get_queryset(self).filter(owner=self.request.user)


class SharedPlaylists(MyPlaylists):
    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return playlists_for(self.request.user).none()
        return (
            PlaylistViewSet.get_queryset(self)
            .filter(viewer_is_editor=True)
            .exclude(owner=self.request.user)
        )


class ProfileTracks(MyTracks):
    permission_classes = [permissions.AllowAny]
    filter_backends = generics.ListAPIView.filter_backends

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return tracks_for(self.request.user).none()
        from apps.moderation.policy import restricted_accounts

        users = (
            get_user_model().objects.filter(is_active=True).exclude(pk__in=restricted_accounts())
        )
        if (
            not self.request.user.is_authenticated
            or self.request.user.username != self.kwargs["username"]
        ):
            users = users.filter(private=False)
        user = get_object_or_404(users, username=self.kwargs["username"])
        return TrackViewSet.get_queryset(self).filter(owner=user)
