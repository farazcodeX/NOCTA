from django.contrib import admin
from .models import Follow, Like, Repost, Comment, Activity, Notification


class SocialReview(admin.ModelAdmin):
    actions = None

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Follow)
class FollowReview(SocialReview):
    list_display = ["id", "follower", "followee", "created_at"]
    list_select_related = ["follower", "followee"]


@admin.register(Like, Repost)
class InteractionReview(SocialReview):
    list_display = ["id", "user", "track", "created_at"]
    list_select_related = ["user", "track"]


@admin.register(Comment)
class CommentReview(InteractionReview):
    list_display = ["id", "user", "track", "offset_ms", "created_at", "updated_at"]


@admin.register(Activity)
class ActivityReview(SocialReview):
    list_display = ["id", "actor", "kind", "track", "playlist", "created_at"]
    list_filter = ["kind"]
    list_select_related = ["actor", "track", "playlist"]


@admin.register(Notification)
class NotificationReview(SocialReview):
    exclude = ["event_key"]
    list_display = ["id", "recipient", "actor", "kind", "read_at", "dismissed", "created_at"]
    list_filter = ["kind", "dismissed"]
    list_select_related = ["recipient", "actor"]
