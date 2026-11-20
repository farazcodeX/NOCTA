from django.urls import path

from .api import OwnerRights, StaffDeclarations, StaffRights

urlpatterns = [
    path("tracks/<uuid:pk>/rights/", OwnerRights.as_view()),
    path("staff/tracks/<uuid:pk>/rights/", StaffRights.as_view()),
    path("staff/tracks/<uuid:pk>/upload-declarations/", StaffDeclarations.as_view()),
]
