from django.contrib import admin
from .models import MediaVersion, ProcessingJob, UploadSession


class MediaReview(admin.ModelAdmin):
    actions = None

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_readonly_fields(self, request, obj=None):
        return self.fields


@admin.register(MediaVersion)
class VersionAdmin(MediaReview):
    fields = (
        "id",
        "track",
        "state",
        "created_at",
        "updated_at",
        "original_bytes",
        "playback_bytes",
        "reserved_bytes",
        "duration",
        "container",
        "codec",
        "sample_rate",
        "channels",
        "bitrate",
        "bit_depth",
        "profile",
        "playback_metadata",
    )
    list_display = ("id", "track", "state", "original_bytes", "reserved_bytes", "profile")
    list_filter = ("state", "codec")
    list_select_related = ("track",)


@admin.register(UploadSession)
class UploadAdmin(MediaReview):
    fields = (
        "id",
        "user",
        "track",
        "state",
        "expected_bytes",
        "reserved_bytes",
        "error",
        "retries",
        "expires_at",
        "created_at",
        "updated_at",
    )
    list_display = ("id", "user", "track", "state", "error", "expires_at")
    list_filter = ("state",)
    list_select_related = ("user", "track")


@admin.register(ProcessingJob)
class JobAdmin(MediaReview):
    fields = (
        "id",
        "version",
        "state",
        "attempts",
        "error",
        "lease_until",
        "available_at",
        "created_at",
        "updated_at",
    )
    list_display = ("id", "state", "attempts", "error", "available_at", "lease_until")
    list_filter = ("state", "error")
