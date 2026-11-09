from django.contrib.auth import get_user_model
from django.db.models import F
from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import AudioAsset, StorageGarbage


@receiver(post_delete, sender=AudioAsset)
def cleanup(sender, instance, **kwargs):
    get_user_model().objects.filter(pk=instance.track.owner_id).update(
        used_bytes=F("used_bytes") - instance.reserved_bytes
    )
    for key in [instance.original_key, instance.playback_key]:
        if key:
            StorageGarbage.objects.get_or_create(key=key)
