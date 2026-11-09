from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from rest_framework_simplejwt.token_blacklist.admin import OutstandingTokenAdmin
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken

from .models import AccountChallenge, AuthSession, User
from .sessions import revoke_all_sessions, revoke_session


@admin.register(User)
class NoctaUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ("NOCTA", {"fields": ("biography", "private", "verified", "quota_bytes", "used_bytes")}),
    )
    readonly_fields = ("used_bytes",)
    list_display = UserAdmin.list_display + ("verified", "is_active")

    def save_model(self, request, obj, form, change):
        previous = User.objects.get(pk=obj.pk) if change else None
        if previous and previous.email != obj.email:
            obj.verified = False
        super().save_model(request, obj, form, change)
        if previous and (
            (previous.is_active and not obj.is_active)
            or previous.email != obj.email
            or previous.password != obj.password
        ):
            revoke_all_sessions(obj)
            AccountChallenge.objects.filter(user=obj, consumed=False).update(consumed=True)


@admin.register(AuthSession)
class AuthSessionAdmin(admin.ModelAdmin):
    fields = ("id", "user", "created_at", "last_used_at", "expires_at", "revoked_at")
    readonly_fields = fields
    list_display = ("id", "user", "created_at", "expires_at", "revoked_at")
    list_filter = ("revoked_at",)
    search_fields = ("user__username",)
    actions = ("revoke_selected",)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Revoke selected authentication sessions", permissions=["change"])
    def revoke_selected(self, request, queryset):
        for session in queryset.select_related("user"):
            revoke_session(session.user, session.pk)
            self.log_change(request, session, "Authentication session revoked")


# Retain blacklist administration but never render stored legacy raw JWTs.
admin.site.unregister(OutstandingToken)


@admin.register(OutstandingToken)
class SafeOutstandingTokenAdmin(OutstandingTokenAdmin):
    fields = ("id", "user", "jti", "created_at", "expires_at")

    def get_readonly_fields(self, request, obj=None):
        return self.fields
