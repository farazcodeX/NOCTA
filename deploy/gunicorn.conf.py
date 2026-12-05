"""No URL-bearing Gunicorn messages may bypass the safe application formatter."""

from django.conf import settings

bind = "0.0.0.0:8000"
workers = 2
timeout = 60
# Django's socket-peer resolver is the sole authority for proxy TLS metadata.
secure_scheme_headers = {}
forwarded_allow_ips = ""
accesslog = None
errorlog = "-"
logconfig_dict = settings.LOGGING
