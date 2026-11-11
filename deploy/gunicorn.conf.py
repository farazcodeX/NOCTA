"""No URL-bearing Gunicorn messages may bypass the safe application formatter."""

from django.conf import settings

bind = "0.0.0.0:8000"
workers = 2
timeout = 60
accesslog = None
errorlog = "-"
logconfig_dict = settings.LOGGING
