from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Prefetch
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import permissions, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError
from rest_framework.response import Response

from .models import Playlist, PlaylistItem
from .policy import playlists_for, require_editor, require_owner, tracks_for
from .serializers import (
    CollaboratorSerializer,
    ItemMutationSerializer,
    PlaylistSerializer,
    TrackSerializer,
)


class Conflict(APIException):
    status_code = 409
    default_detail = "Playlist revision changed; reload and retry"


class TrackViewSet(viewsets.ModelViewSet):
    serializer_class = TrackSerializer
    search_fields = ["title", "description", "owner__username"]
    ordering_fields = ["created_at", "title"]
    filterset_fields = ["genre", "owner"]

    def get_queryset(self):
        qs = tracks_for(self.request.user).order_by("-created_at", "id")
        tag = self.request.query_params.get("tag")
        if tag:
            qs = qs.filter(tags__contains=[tag.lower()])
        return qs

    def perform_create(self, serializer):
        if not self.request.user.verified:
            raise PermissionDenied("Verify your email before uploading or publishing")
        serializer.save(owner=self.request.user)

    def perform_update(self, serializer):
        require_owner(self.request.user, serializer.instance)
        if serializer.instance.taken_down:
            raise PermissionDenied("Track is under moderation")
        serializer.save()

    def perform_destroy(self, instance):
        require_owner(self.request.user, instance)
        with transaction.atomic():
            instance.deleted = True
            instance.save(update_fields=["deleted", "updated_at"])
            if hasattr(instance, "audio"):
                instance.audio.delete()


class PlaylistViewSet(viewsets.ModelViewSet):
    serializer_class = PlaylistSerializer
    search_fields = ["title", "description"]
    ordering_fields = ["created_at", "title"]

    def get_queryset(self):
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
        serializer.save(owner=self.request.user)

    def perform_update(self, serializer):
        require_owner(self.request.user, serializer.instance)
        serializer.save()

    def perform_destroy(self, instance):
        require_owner(self.request.user, instance)
        instance.deleted = True
        instance.save(update_fields=["deleted", "updated_at"])

    @action(
        detail=True,
        methods=["put"],
        serializer_class=ItemMutationSerializer,
        permission_classes=[permissions.IsAuthenticated],
    )
    def items(self, request, pk=None):
        playlist = self.get_object()
        require_editor(request.user, playlist)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            playlist = Playlist.objects.select_for_update().get(pk=playlist.pk)
            require_editor(request.user, playlist)
            if playlist.revision != serializer.validated_data["revision"]:
                raise Conflict()
            playlist.items.all().delete()
            PlaylistItem.objects.bulk_create(
                [
                    PlaylistItem(playlist=playlist, track_id=t, position=i)
                    for i, t in enumerate(serializer.validated_data["tracks"])
                ]
            )
            playlist.revision += 1
            playlist.save(update_fields=["revision", "updated_at"])
        return Response({"revision": playlist.revision})

    @action(
        detail=True,
        methods=["put", "delete"],
        serializer_class=CollaboratorSerializer,
        permission_classes=[permissions.IsAuthenticated],
    )
    @transaction.atomic
    def collaborators(self, request, pk=None):
        playlist = Playlist.objects.select_for_update().get(pk=self.get_object().pk)
        require_owner(request.user, playlist)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = (
            get_user_model()
            .objects.filter(pk=serializer.validated_data["user"], is_active=True)
            .first()
        )
        if not user or user.pk == request.user.pk:
            raise ValidationError("Choose another active user")
        if request.method == "PUT":
            playlist.collaborators.add(user)
        else:
            playlist.collaborators.remove(user)
        return Response(status=204)


PlaylistViewSet.items = extend_schema(
    responses=inline_serializer(
        name="PlaylistRevision", fields={"revision": serializers.IntegerField()}
    )
)(PlaylistViewSet.items)
PlaylistViewSet.collaborators = extend_schema(responses={204: None})(PlaylistViewSet.collaborators)
