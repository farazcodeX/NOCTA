from django.contrib import admin

from .models import Playlist, PlaylistItem, Track


class ReviewAdmin(admin.ModelAdmin):
    """Review only; writes use the catalog services and audited moderation API."""

    actions = None

    def get_readonly_fields(self, request, obj=None):
        return [field.name for field in self.model._meta.fields + self.model._meta.many_to_many]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False


class PlaylistItemInline(admin.TabularInline):
    model = PlaylistItem
    fields = ("track", "position", "created_at")
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Track)
class TrackAdmin(ReviewAdmin):
    list_display = (
        "id",
        "title",
        "owner",
        "status",
        "visibility",
        "media_ready",
        "taken_down",
        "deleted",
        "published_at",
    )
    list_filter = ("status", "visibility", "taken_down", "deleted")
    search_fields = ("title", "owner__username", "genre")
    list_select_related = ("owner", "audio")

    @admin.display(boolean=True, description="Ready audio metadata")
    def media_ready(self, obj):
        return hasattr(obj, "audio") and obj.audio.state == "ready"


@admin.register(Playlist)
class PlaylistAdmin(ReviewAdmin):
    list_display = ("id", "title", "owner", "visibility", "revision", "taken_down", "deleted")
    list_filter = ("visibility", "taken_down", "deleted")
    search_fields = ("title", "owner__username")
    list_select_related = ("owner",)
    inlines = (PlaylistItemInline,)


@admin.register(PlaylistItem)
class PlaylistItemAdmin(ReviewAdmin):
    list_display = ("id", "playlist", "track", "position", "created_at")
    list_select_related = ("playlist", "track")
    search_fields = ("playlist__title", "track__title")
