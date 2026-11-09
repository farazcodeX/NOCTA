from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class NoctaUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ("NOCTA", {"fields": ("biography", "private", "verified", "quota_bytes", "used_bytes")}),
    )
    readonly_fields = ("used_bytes",)
