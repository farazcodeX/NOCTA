from django.urls import path

from .views import AudioView, PlaybackTicket, Stream, Waveform

urlpatterns = [
    path("tracks/<uuid:pk>/" + name + "/", view.as_view())
    for name, view in [("audio", AudioView), ("stream", Stream), ("waveform", Waveform)]
]
urlpatterns += [path("tracks/<uuid:pk>/playback-ticket/", PlaybackTicket.as_view())]
