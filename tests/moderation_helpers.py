from django.contrib.auth.models import Permission
from django.core.cache import cache
from django_otp.oath import totp
from django_otp.plugins.otp_totp.models import TOTPDevice
from apps.accounts.sessions import issue_session

PASSWORD = "Staff-Only-Long-test-password-427!"


def authenticate_staff(client, staff):
    staff.set_password(PASSWORD)
    staff.save()
    staff.user_permissions.set(Permission.objects.filter(content_type__app_label="moderation"))
    token = issue_session(staff)
    client.force_authenticate(staff, token.access_token)
    key = f"staff-mfa:{staff.pk}:{token['sid']}:{staff.token_version}"
    if not cache.get(key):
        device = TOTPDevice.objects.create(user=staff, name="test", confirmed=True)
        response = client.post(
            "/api/v1/staff/mfa/",
            {
                "password": PASSWORD,
                "device": device.persistent_id,
                "token": str(totp(device.bin_key)),
            },
        )
        assert response.status_code == 200, response.data
    return token
