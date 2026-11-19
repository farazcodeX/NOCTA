from django.urls import path

from . import upload_views as upload

from .views import AudioView, PlaybackTicket, Stream, Waveform

urlpatterns = [
    path("tracks/<uuid:pk>/" + name + "/", view.as_view())
    for name, view in [("audio", AudioView), ("stream", Stream), ("waveform", Waveform)]
]
urlpatterns += [path("tracks/<uuid:pk>/playback-ticket/", PlaybackTicket.as_view())]

urlpatterns += [
    path("tracks/<uuid:pk>/uploads/", upload.Initiate.as_view()),
    path("uploads/<uuid:pk>/", upload.Status.as_view()),
    path("uploads/<uuid:pk>/content/", upload.Content.as_view()),
    path("uploads/<uuid:pk>/complete/", upload.Complete.as_view()),
    path("uploads/<uuid:pk>/retry/", upload.Retry.as_view()),
]
urlpatterns += [path("media/health/", upload.PipelineHealth.as_view())]

urlpatterns += [
    path("me/uploads/", upload.MyUploads.as_view()),
    path("me/upload-settings/", upload.UploadSettings.as_view()),
]
