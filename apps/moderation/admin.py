from django_otp.plugins.otp_totp.models import TOTPDevice
from django.contrib.auth.models import Group
from django.contrib.auth.admin import GroupAdmin
from .models import (
    Case,
    CopyrightComplaint,
    ContentRestriction,
    AccountEnforcement,
    Appeal,
    AuditEvent,
    Evidence,
)
from django.contrib import admin

from .models import ModerationAction, Report


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ["id", "reason", "status", "created_at"]
    list_filter = ["reason", "status"]
    readonly_fields = [f.name for f in Report._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ModerationAction)
class ActionAdmin(admin.ModelAdmin):
    readonly_fields = [f.name for f in ModerationAction._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class ImmutableAdmin(admin.ModelAdmin):
    actions = None

    def get_readonly_fields(self, request, obj=None):
        return [f.name for f in self.model._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_view_permission(self, request, obj=None):
        permission = (
            "review_copyright"
            if self.model == CopyrightComplaint
            else "read_audit"
            if self.model in {AuditEvent, Evidence}
            else "review_cases"
        )
        return request.user.has_perm("moderation." + permission)


for model in [
    Case,
    CopyrightComplaint,
    ContentRestriction,
    AccountEnforcement,
    Appeal,
    AuditEvent,
    Evidence,
]:
    admin.site.register(model, ImmutableAdmin)


# Group permissions can grant access to sensitive staff functions; only verified
# administrators may change them, and the exact permission set is audited.
admin.site.unregister(Group)


@admin.register(Group)
class StaffGroupAdmin(GroupAdmin):
    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return False

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        from .services import audit

        audit(
            request.user,
            "staff.group.changed",
            form.instance,
            request=request,
            permissions=list(form.instance.permissions.values_list("codename", flat=True)),
        )


# Device mutations must use audited enrollment/recovery, never raw seed forms.
admin.site.unregister(TOTPDevice)


@admin.register(TOTPDevice)
class StaffDeviceAdmin(ImmutableAdmin):
    fields = ("id", "user", "name", "confirmed", "last_t")

    def get_readonly_fields(self, request, obj=None):
        return self.fields

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser
