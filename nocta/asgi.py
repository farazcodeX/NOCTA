"""ASGI entry point; production currently deploys WSGI/Gunicorn."""

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "nocta.settings.production")
application = get_asgi_application()
