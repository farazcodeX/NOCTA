"""Batched, privacy-filtered summaries shared by public serializers."""

from django.db.models import Count, Q, Value
from rest_framework import serializers
from .models import Follow, Like, Repost, Comment
from apps.moderation.policy import visible, restricted_accounts


def prime_tracks(objects, context):
    ids = [o.pk for o in objects]
    cache = context.setdefault("_track_social", {})
    missing = [pk for pk in ids if pk not in cache]
    if not missing:
        return
    user = context["request"].user
    rows = {
        pk: {
            "likes_count": 0,
            "reposts_count": 0,
            "comments_count": 0,
            "liked": None if not user.is_authenticated else False,
            "reposted": None if not user.is_authenticated else False,
        }
        for pk in missing
    }
    parts = []
    for model, field, flag in [
        (Like, "likes_count", "liked"),
        (Repost, "reposts_count", "reposted"),
        (Comment, "comments_count", None),
    ]:
        own_filter = Q(user=user) if user.is_authenticated else Q(pk__isnull=True)
        parts.append(
            visible(
                model.objects.all(),
                "comment" if model == Comment else "repost" if model == Repost else "like",
            )
            .exclude(user_id__in=restricted_accounts())
            .filter(track_id__in=missing)
            .order_by()
            .values("track_id")
            .annotate(
                total=Count("pk", filter=Q(user__is_active=True, user__private=False)),
                own=Count("pk", filter=own_filter),
                metric=Value(field),
            )
            .values("track_id", "total", "own", "metric")
        )
    for row in parts[0].union(*parts[1:], all=True):
        rows[row["track_id"]][row["metric"]] = row["total"]
        flag = {"likes_count": "liked", "reposts_count": "reposted"}.get(row["metric"])
        if flag and user.is_authenticated:
            rows[row["track_id"]][flag] = bool(row["own"])
    cache.update(rows)


def prime_profiles(objects, context):
    ids = [o.pk for o in objects]
    cache = context.setdefault("_profile_social", {})
    missing = [pk for pk in ids if pk not in cache]
    if not missing:
        return
    user = context["request"].user
    rows = {
        pk: {
            "followers_count": 0,
            "following_count": 0,
            "following": None if not user.is_authenticated else False,
        }
        for pk in missing
    }
    for key, other, label in [
        ("followee_id", "follower", "followers_count"),
        ("follower_id", "followee", "following_count"),
    ]:
        for row in (
            Follow.objects.filter(
                **{key + "__in": missing, other + "__is_active": True, other + "__private": False}
            )
            .exclude(**{other + "_id__in": restricted_accounts()})
            .values(key)
            .annotate(total=Count("pk"))
        ):
            rows[row[key]][label] = row["total"]
    if user.is_authenticated:
        for pk in Follow.objects.filter(follower=user, followee_id__in=missing).values_list(
            "followee_id", flat=True
        ):
            rows[pk]["following"] = True
    cache.update(rows)


class TrackList(serializers.ListSerializer):
    def to_representation(self, data):
        rows = list(data.all() if hasattr(data, "all") else data)
        prime_tracks(rows, self.context)
        return super().to_representation(rows)


class ProfileList(serializers.ListSerializer):
    def to_representation(self, data):
        rows = list(data.all() if hasattr(data, "all") else data)
        prime_profiles(rows, self.context)
        return super().to_representation(rows)


class TrackSummary(serializers.Serializer):
    likes_count = serializers.IntegerField(read_only=True)
    reposts_count = serializers.IntegerField(read_only=True)
    comments_count = serializers.IntegerField(read_only=True)
    liked = serializers.BooleanField(read_only=True, allow_null=True)
    reposted = serializers.BooleanField(read_only=True, allow_null=True)

    def to_representation(self, obj):
        prime_tracks([obj], self.context)
        return self.context["_track_social"][obj.pk]


class ProfileSummary(serializers.Serializer):
    followers_count = serializers.IntegerField(read_only=True)
    following_count = serializers.IntegerField(read_only=True)
    following = serializers.BooleanField(read_only=True, allow_null=True)

    def to_representation(self, obj):
        prime_profiles([obj], self.context)
        return self.context["_profile_social"][obj.pk]
