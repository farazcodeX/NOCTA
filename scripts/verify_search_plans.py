"""Representative synthetic metadata plan inspection; all inserted rows roll back."""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main():
    from nocta.config import load_local_env

    load_local_env(Path(__file__).resolve().parents[1] / ".env")
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "nocta.settings.development")
    import django

    django.setup()
    from django.contrib.auth import get_user_model
    from django.db import transaction, connection
    from django.utils import timezone
    from apps.catalog.models import Track
    from apps.audio.models import AudioAsset
    from apps.discovery.queries import search, popularity, public_tracks, matched

    with transaction.atomic():
        owner = get_user_model().objects.create_user(
            username="plan-" + os.urandom(8).hex(), email=os.urandom(8).hex() + "@example.com"
        )
        rows = Track.objects.bulk_create(
            [
                Track(
                    owner=owner,
                    title=("quartz nebula" if i == 1 else "synthetic song " + str(i)),
                    description="generated query-plan fixture",
                    genre="ambient",
                    status="published",
                    visibility="public",
                    published_at=timezone.now(),
                )
                for i in range(3000)
            ]
        )
        AudioAsset.objects.bulk_create(
            [
                AudioAsset(
                    track=t,
                    original_key="fixture",
                    original_bytes=0,
                    reserved_bytes=0,
                    duration=100,
                    codec="mp3",
                    sample_rate=44100,
                    state="ready",
                )
                for t in rows
            ]
        )
        with connection.cursor() as cursor:
            cursor.execute("ANALYZE catalog_track")
            cursor.execute("ANALYZE audio_audioasset")
            cursor.execute("ANALYZE accounts_user")
        plans = {
            name: json.loads(qs.explain(format="json", analyze=True, buffers=True))
            for name, qs in [
                ("search", search("quartz nebula", "track")),
                (
                    "text_index_probe",
                    matched(
                        Track.objects.all(),
                        "quartz nebula",
                        ["title", "description", "genre", "tags"],
                        "title",
                    ),
                ),
                ("recent", public_tracks().order_by("-published_at", "id")[:20]),
                ("trending", popularity(public_tracks(), True)[:20]),
            ]
        }
        # Diagnostic only: show whether matching indexes are usable, separately
        # from the planner's natural choice on this small synthetic catalog.
        with connection.cursor() as cursor:
            cursor.execute("SET LOCAL enable_seqscan = off")
        probe = matched(
            Track.objects.all(), "quartz nebula", ["title", "description", "genre", "tags"], "title"
        )
        plans["forced_index_diagnostic"] = json.loads(
            probe.explain(format="json", analyze=True, buffers=True)
        )
        print(json.dumps({"synthetic_tracks": 3000, "plans": plans}, indent=2))
        transaction.set_rollback(True)


if __name__ == "__main__":
    main()
