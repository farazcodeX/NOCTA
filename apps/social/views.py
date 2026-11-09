from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema, extend_schema_view, inline_serializer
from rest_framework import generics, permissions, serializers
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.catalog.policy import playlists_for, tracks_for

from .models import Activity, Comment, Follow, Like, Repost
from .serializers import ActivitySerializer, CommentSerializer


class EmptySerializer(serializers.Serializer):
    pass


class TrackAction(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = EmptySerializer
    model = Like
    kind = "like"

    @transaction.atomic
    def put(self, request, pk):
        track = get_object_or_404(
            tracks_for(request.user),
            pk=pk,
            status="published",
            taken_down=False,
            owner__is_active=True,
        )
        _, created = self.model.objects.get_or_create(user=request.user, track=track)
        if created:
            Activity.objects.create(actor=request.user, track=track, kind=self.kind)
        return Response(status=204)

    @transaction.atomic
    def delete(self, request, pk):
        # Users may remove their own association even if access has since changed.
        self.model.objects.filter(user=request.user, track_id=pk).delete()
        Activity.objects.filter(actor=request.user, track_id=pk, kind=self.kind).delete()
        return Response(status=204)


class RepostAction(TrackAction):
    model = Repost
    kind = "repost"


class FollowAction(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = EmptySerializer

    def put(self, request, username):
        user = get_object_or_404(get_user_model(), username=username, is_active=True, private=False)
        if user.pk == request.user.pk:
            raise ValidationError("Cannot follow yourself")
        Follow.objects.get_or_create(follower=request.user, followee=user)
        return Response(status=204)

    def delete(self, request, username):
        Follow.objects.filter(follower=request.user, followee__username=username).delete()
        return Response(status=204)


class Comments(generics.ListCreateAPIView):
    serializer_class = CommentSerializer
    ordering_fields = ["created_at", "timestamp"]

    def get_track(self):
        return get_object_or_404(
            tracks_for(self.request.user), pk=self.kwargs["pk"], taken_down=False
        )

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Comment.objects.none()
        return Comment.objects.filter(track=self.get_track(), user__is_active=True).order_by(
            "created_at", "id"
        )

    def get_serializer_context(self):
        return {
            **super().get_serializer_context(),
            "track": None if getattr(self, "swagger_fake_view", False) else self.get_track(),
        }

    @transaction.atomic
    def perform_create(self, serializer):
        track = self.get_track()
        serializer.save(user=self.request.user, track=track)
        Activity.objects.create(actor=self.request.user, track=track, kind="comment")


class CommentDetail(generics.DestroyAPIView):
    serializer_class = CommentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Comment.objects.filter(track__in=tracks_for(self.request.user))

    def perform_destroy(self, instance):
        if instance.user_id != self.request.user.pk:
            raise PermissionDenied("Only the comment author may delete it")
        instance.delete()


class Feed(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ActivitySerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Activity.objects.none()
        follows = Follow.objects.filter(follower=self.request.user).values("followee_id")
        return (
            Activity.objects.filter(
                Q(actor_id__in=follows) | Q(actor=self.request.user),
                Q(actor__private=False) | Q(actor=self.request.user),
                actor__is_active=True,
                track__in=tracks_for(self.request.user),
            )
            .select_related("actor", "track")
            .order_by("-created_at", "id")
        )


class Share(generics.GenericAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = EmptySerializer
    kind = "track"

    def get(self, request, pk):
        qs = tracks_for(request.user) if self.kind == "track" else playlists_for(request.user)
        obj = get_object_or_404(qs, pk=pk)
        plural = "tracks" if self.kind == "track" else "playlists"
        return Response(
            {
                "id": obj.pk,
                "title": obj.title,
                "api_url": f"/api/v1/{plural}/{obj.pk}/",
                "visibility": obj.visibility,
            }
        )


class PlaylistShare(Share):
    kind = "playlist"


for cls in [TrackAction, RepostAction, FollowAction]:
    extend_schema_view(
        put=extend_schema(responses={204: None}), delete=extend_schema(responses={204: None})
    )(cls)
for cls in [Share, PlaylistShare]:
    extend_schema_view(
        get=extend_schema(
            responses=inline_serializer(
                name=cls.__name__ + "Metadata",
                fields={
                    "id": serializers.UUIDField(),
                    "title": serializers.CharField(),
                    "api_url": serializers.CharField(),
                    "visibility": serializers.CharField(),
                },
            )
        )
    )(cls)


class UserActivity(Feed):
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Activity.objects.none()
        user = get_object_or_404(
            get_user_model(), username=self.kwargs["username"], private=False, is_active=True
        )
        return (
            Activity.objects.filter(actor=user, track__in=tracks_for(self.request.user))
            .select_related("actor", "track")
            .order_by("-created_at", "id")
        )


class MyLikes(generics.ListAPIView):
    from apps.catalog.serializers import TrackSerializer

    serializer_class = TrackSerializer
    permission_classes = [permissions.IsAuthenticated]
    relation = "like"

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return tracks_for(self.request.user).none()
        return (
            tracks_for(self.request.user)
            .filter(**{self.relation + "__user": self.request.user})
            .order_by("-" + self.relation + "__created_at", "id")
        )


class MyReposts(MyLikes):
    relation = "repost"


class FollowList(generics.ListAPIView):
    from apps.accounts.serializers import ProfileSerializer

    serializer_class = ProfileSerializer
    permission_classes = [permissions.AllowAny]
    direction = "followers"

    def get_queryset(self):
        User = get_user_model()
        if getattr(self, "swagger_fake_view", False):
            return User.objects.none()
        user = get_object_or_404(
            User, username=self.kwargs["username"], private=False, is_active=True
        )
        lookup = (
            {"following__followee": user}
            if self.direction == "followers"
            else {"followers__follower": user}
        )
        return User.objects.filter(**lookup, private=False, is_active=True).order_by("username")


class FollowingList(FollowList):
    direction = "following"
