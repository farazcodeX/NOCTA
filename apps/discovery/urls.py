from django.urls import path
from .recommendations import Recommendations
from .views import Search, Browse, Taxonomy, StartSession, CompleteSession

urlpatterns = [
    path("search/", Search.as_view()),
    path("discovery/tracks/", Browse.as_view()),
    path("discovery/recommendations/", Recommendations.as_view()),
    path("discovery/taxonomy/", Taxonomy.as_view()),
    path("tracks/<uuid:pk>/playback-sessions/", StartSession.as_view()),
    path("playback-sessions/<uuid:pk>/complete/", CompleteSession.as_view()),
]
