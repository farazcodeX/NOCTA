from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Sum
from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import AudioAsset, MediaVersion, ProcessingJob, StorageGarbage, UploadSession


@receiver(post_delete, sender=AudioAsset)
def cleanup(sender, instance, **kwargs):
    with transaction.atomic():
        owner = (
            get_user_model()
            .objects.select_for_update(no_key=True)
            .filter(pk=instance.track.owner_id)
            .first()
        )
        versions = MediaVersion.objects.filter(track_id=instance.track_id)
        sessions = UploadSession.objects.filter(track_id=instance.track_id)
        release = (versions.aggregate(n=Sum("reserved_bytes"))["n"] or 0) + (
            sessions.aggregate(n=Sum("reserved_bytes"))["n"] or 0
        )
        if not versions.exists():
            release += instance.reserved_bytes
        keys = {instance.original_key, instance.playback_key}
        for original, playback in versions.values_list("original_key", "playback_key"):
            keys.update([original, playback])
        for session in sessions.only("staging_key", "state", "version_id").iterator():
            keys.update(session.abandoned_storage_keys())
        for key in sorted(keys - {""}):
            StorageGarbage.objects.get_or_create(key=key)
        versions.update(state="cancelled", reserved_bytes=0)
        sessions.update(state="cancelled", reserved_bytes=0)
        ProcessingJob.objects.filter(version__track_id=instance.track_id).update(
            state="cancelled", lease_token=None
        )
        if owner:
            owner.used_bytes = max(0, owner.used_bytes - release)
            owner.save(update_fields=["used_bytes"])
