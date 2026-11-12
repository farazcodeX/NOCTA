"""Protected image routes shared by DTOs; authorization remains in ImageView."""

from urllib.parse import quote


def image_url(kind, identity, stored_image):
    if not stored_image:
        return None
    identity = quote(str(identity), safe="")
    if kind in {"profile", "artist"}:
        return f"/api/v1/users/{identity}/avatar/"
    collection = {"track": "tracks", "playlist": "playlists"}[kind]
    return f"/api/v1/{collection}/{identity}/artwork/"
