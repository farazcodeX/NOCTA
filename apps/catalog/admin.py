from django.contrib import admin

from .models import Playlist, PlaylistItem, Track

admin.site.register([Track, Playlist, PlaylistItem])
