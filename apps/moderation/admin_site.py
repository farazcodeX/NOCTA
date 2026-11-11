from django_otp.admin import OTPAdminSite


class StaffAdminSite(OTPAdminSite):
    site_header = "NOCTA verified staff"
