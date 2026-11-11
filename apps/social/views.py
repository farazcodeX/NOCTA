from django.contrib.auth import get_user_model
from django.db.models import Q
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import (
    extend_schema,
    extend_schema_view,
    inline_serializer,
    OpenApiParameter,
)
from rest_framework import generics, permissions, serializers
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.catalog.policy import playlists_for, tracks_for

from .models import Activity, Comment, Follow, Like, Repost
from apps.moderation.policy import visible, restricted_accounts, content_ids
from . import services, policy
from .pagination import FeedPagination
from rest_framework.throttling import ScopedRateThrottle
from .serializers import ActivitySerializer, CommentSerializer


class SocialResponseMixin:
    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        return response


class EmptySerializer(serializers.Serializer):
    pass


class TrackAction(SocialResponseMixin, generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = EmptySerializer
    model = Like
    kind = "like"

    def put(self, request, pk):
        services.track_action(request.user, pk, self.kind)
        return Response(status=204)

    def delete(self, request, pk):
        services.track_action(request.user, pk, self.kind, remove=True)
        return Response(status=204)


class RepostAction(TrackAction):
    model = Repost
    kind = "repost"


class FollowAction(SocialResponseMixin, generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = EmptySerializer

    def put(self, request, username):
        services.follow(request.user, username)
        return Response(status=204)

    def delete(self, request, username):
        services.follow(request.user, username, remove=True)
        return Response(status=204)


class Comments(SocialResponseMixin, generics.ListCreateAPIView):
    filter_backends = []
    serializer_class = CommentSerializer
    ordering_fields = ["created_at", "timestamp"]

    def get_track(self):
        return get_object_or_404(
            tracks_for(self.request.user), pk=self.kwargs["pk"], taken_down=False
        )

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Comment.objects.none()
        ordering = self.request.query_params.get("ordering", "created_at")
        fields = {
            "created_at": "created_at",
            "-created_at": "-created_at",
            "timestamp": "offset_ms",
            "-timestamp": "-offset_ms",
            "timestamp_ms": "offset_ms",
            "-timestamp_ms": "-offset_ms",
        }
        if ordering not in fields:
            raise ValidationError("Unsupported comment ordering")
        return (
            visible(Comment.objects.all(), "comment")
            .filter(
                Q(user__private=False) | Q(user=self.request.user)
                if self.request.user.is_authenticated
                else Q(user__private=False),
                track=self.get_track(),
                user__is_active=True,
            )
            .select_related("user")
            .order_by(fields[ordering], "id")
        )

    def get_serializer_context(self):
        return {
            **super().get_serializer_context(),
            "track": None if getattr(self, "swagger_fake_view", False) else self.get_track(),
        }

    def perform_create(self, serializer):
        key = self.request.headers.get("Idempotency-Key")
        if key is not None and (not key.strip() or len(key) > 100):
            raise ValidationError("Invalid Idempotency-Key")
        serializer.instance = services.create_comment(
            self.request.user, self.kwargs["pk"], serializer.validated_data, key
        )


class CommentDetail(SocialResponseMixin, generics.RetrieveUpdateDestroyAPIView):
    serializer_class = CommentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return (
            visible(Comment.objects.all(), "comment")
            .filter(
                Q(user=self.request.user)
                | Q(
                    track__in=tracks_for(self.request.user),
                    user__is_active=True,
                    user__private=False,
                )
            )
            .select_related("user")
        )

    def perform_update(self, serializer):
        serializer.instance = services.edit_comment(
            self.request.user, serializer.instance.pk, serializer.validated_data
        )

    def perform_destroy(self, instance):
        services.edit_comment(self.request.user, instance.pk)


class Feed(SocialResponseMixin, generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ActivitySerializer

    pagination_class = FeedPagination
    filter_backends = []

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Activity.objects.none()
        follows = Follow.objects.filter(follower=self.request.user).values("followee_id")
        return (
            policy.activities()
            .filter(Q(actor_id__in=follows) | Q(actor=self.request.user))
            .order_by("-created_at", "-id")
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
            get_user_model().objects.exclude(pk__in=restricted_accounts()),
            username=self.kwargs["username"],
            private=False,
            is_active=True,
        )
        qs = policy.activities().filter(actor=user, playlist__isnull=True)
        kind = self.request.query_params.get("kind")
        if kind:
            if kind not in {"like", "repost", "comment", "publish_track"}:
                raise ValidationError("Invalid activity kind")
            qs = qs.filter(kind=kind)
        return qs.order_by("-created_at", "-id")


class MyLikes(SocialResponseMixin, generics.ListAPIView):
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

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return super().get_queryset()
        return (
            super()
            .get_queryset()
            .exclude(repost__pk__in=content_ids("repost"), repost__user=self.request.user)
        )


class FollowList(SocialResponseMixin, generics.ListAPIView):
    from apps.accounts.serializers import ProfileSerializer

    serializer_class = ProfileSerializer
    permission_classes = [permissions.AllowAny]
    direction = "followers"

    def get_queryset(self):
        User = get_user_model()
        if getattr(self, "swagger_fake_view", False):
            return User.objects.none()
        user = get_object_or_404(
            User.objects.exclude(pk__in=restricted_accounts()),
            username=self.kwargs["username"],
            private=False,
            is_active=True,
        )
        lookup = (
            {"following__followee": user}
            if self.direction == "followers"
            else {"followers__follower": user}
        )
        return (
            User.objects.exclude(pk__in=restricted_accounts())
            .filter(**lookup, private=False, is_active=True)
            .order_by("username")
        )


class FollowingList(FollowList):
    direction = "following"


# Explicit scopes also apply when test settings disable default throttles.
for cls, scope in [
    (TrackAction, "social_interaction"),
    (FollowAction, "social_follow"),
    (Comments, "social_comment"),
    (CommentDetail, "social_comment"),
    (Feed, "social_read"),
    (UserActivity, "social_read"),
    (MyLikes, "social_read"),
    (FollowList, "social_read"),
]:
    cls.throttle_classes = [ScopedRateThrottle]
    cls.throttle_scope = scope


Comments = extend_schema_view(
    get=extend_schema(
        parameters=[
            OpenApiParameter(
                "ordering",
                str,
                enum=[
                    "created_at",
                    "-created_at",
                    "timestamp",
                    "-timestamp",
                    "timestamp_ms",
                    "-timestamp_ms",
                ],
            )
        ]
    )
)(Comments)
UserActivity = extend_schema_view(
    get=extend_schema(
        parameters=[
            OpenApiParameter("kind", str, enum=["like", "repost", "comment", "publish_track"])
        ]
    )
)(UserActivity)
