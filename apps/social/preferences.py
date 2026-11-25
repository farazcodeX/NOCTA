"""Recipient policy shared by direct and publication notification delivery."""

from .models import NotificationPreference

CATEGORY_KINDS = {
    "social": ("follow", "like", "repost", "comment"),
    "music": ("publish_track", "publish_playlist"),
}
KIND_CATEGORY = {kind: category for category, kinds in CATEGORY_KINDS.items() for kind in kinds}


def opted_out(kind):
    return NotificationPreference.objects.filter(**{KIND_CATEGORY[kind]: False}).values("user_id")
