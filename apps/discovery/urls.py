from django.urls import path
from .history import HistoryComplete, HistoryItem, HistoryList
from .artist_highlights import ArtistHighlights
from .recommendations import Recommendations
from .views import Search, Browse, Taxonomy, StartSession, CompleteSession

urlpatterns = [
    path("me/recently-played/", HistoryList.as_view()),
    path("me/recently-played/<uuid:pk>/", HistoryItem.as_view()),
    path("playback-sessions/<uuid:pk>/recently-played/", HistoryComplete.as_view()),
    path("users/<str:username>/artist-highlights/", ArtistHighlights.as_view()),
    path("search/", Search.as_view()),
    path("discovery/tracks/", Browse.as_view()),
    path("discovery/recommendations/", Recommendations.as_view()),
    path("discovery/taxonomy/", Taxonomy.as_view()),
    path("tracks/<uuid:pk>/playback-sessions/", StartSession.as_view()),
    path("playback-sessions/<uuid:pk>/complete/", CompleteSession.as_view()),
]
