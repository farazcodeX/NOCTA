from django.contrib import admin
from .models import TrackDailyStats


@admin.register(TrackDailyStats)
class StatisticsAdmin(admin.ModelAdmin):
    list_display = ["track", "day", "plays"]
    list_filter = ["day"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
