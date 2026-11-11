from django.contrib.admin.apps import AdminConfig


class ModerationAdminConfig(AdminConfig):
    default_site = "apps.moderation.admin_site.StaffAdminSite"
