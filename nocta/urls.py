from apps.moderation.api import CaseHistory
from apps.moderation.api import CaseLink
from apps.moderation.api import ContentNotices
from apps.moderation.api import ReviewAccess, StaffRoles
from apps.moderation.api import (
    CaseViewSet,
    CopyrightViewSet,
    CopyrightReviewViewSet,
    AppealViewSet,
    AppealReviewViewSet,
    AuditViewSet,
    StaffMFA,
    Notices,
)

from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView
from rest_framework.routers import DefaultRouter

from apps.catalog.discovery import ArtistDiscovery, Discovery, PlaylistDiscovery
from apps.catalog.media import Avatar, ImageView, PlaylistArtwork
from apps.catalog.views import (
    MyPlaylists,
    MyTracks,
    PlaylistViewSet,
    ProfileTracks,
    SharedPlaylists,
    TrackViewSet,
)
from apps.moderation.views import ReportViewSet

from . import schema  # noqa: F401
from .health import health, live, ready

handler400 = "nocta.errors.bad_request"
handler403 = "nocta.errors.permission_denied"
handler404 = "nocta.errors.not_found"
handler500 = "nocta.errors.server_error"


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/health/", health),
    path("api/v1/health/live/", live),
    path("api/v1/health/ready/", ready),
    path("api/v1/schema/", SpectacularAPIView.as_view(), name="schema"),
]

urlpatterns += [path("api/v1/", include("apps.accounts.urls"))]


router = DefaultRouter()
router.register("tracks", TrackViewSet, basename="track")
router.register("playlists", PlaylistViewSet, basename="playlist")
urlpatterns += [path("api/v1/", include(router.urls))]
urlpatterns += [path("api/v1/", include("apps.audio.urls"))]

urlpatterns += [
    path("api/v1/", include("apps.social.urls")),
    path("api/v1/discovery/", Discovery.as_view()),
]

moderation_router = DefaultRouter()
moderation_router.register("reports", ReportViewSet, basename="report")
urlpatterns += [path("api/v1/", include(moderation_router.urls))]

urlpatterns += [
    path("api/v1/tracks/<uuid:pk>/artwork/", ImageView.as_view()),
    path("api/v1/playlists/<uuid:pk>/artwork/", PlaylistArtwork.as_view()),
    path("api/v1/users/<str:username>/avatar/", Avatar.as_view()),
]

urlpatterns += [
    path("api/v1/discovery/artists/", ArtistDiscovery.as_view()),
    path("api/v1/discovery/playlists/", PlaylistDiscovery.as_view()),
]

urlpatterns += [
    path("api/v1/me/tracks/", MyTracks.as_view()),
    path("api/v1/me/playlists/shared/", SharedPlaylists.as_view()),
    path("api/v1/me/playlists/", MyPlaylists.as_view()),
    path("api/v1/users/<str:username>/tracks/", ProfileTracks.as_view()),
]

urlpatterns += [path("api/v1/", include("apps.discovery.urls"))]


security_router = DefaultRouter()
for prefix, view, basename in [
    ("copyright-complaints", CopyrightViewSet, "copyright"),
    ("appeals", AppealViewSet, "appeal"),
    ("staff/cases", CaseViewSet, "moderation-case"),
    ("staff/copyright", CopyrightReviewViewSet, "copyright-review"),
    ("staff/appeals", AppealReviewViewSet, "appeal-review"),
    ("staff/audit", AuditViewSet, "moderation-audit"),
]:
    security_router.register(prefix, view, basename=basename)
urlpatterns += [
    path("api/v1/", include(security_router.urls)),
    path("api/v1/staff/mfa/", StaffMFA.as_view()),
    path("api/v1/me/restrictions/", Notices.as_view()),
]

urlpatterns += [
    path("api/v1/review-access/", ReviewAccess.as_view()),
    path("api/v1/staff/roles/", StaffRoles.as_view()),
]

urlpatterns += [path("api/v1/me/content-restrictions/", ContentNotices.as_view())]

urlpatterns += [path("api/v1/staff/cases/<uuid:pk>/link-report/", CaseLink.as_view())]

urlpatterns += [path("api/v1/staff/cases/<uuid:pk>/history/", CaseHistory.as_view())]
