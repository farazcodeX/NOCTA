from django.urls import path

from . import views as v
from . import notification_views as n

urlpatterns = [
    path("tracks/<uuid:pk>/like/", v.TrackAction.as_view()),
    path("tracks/<uuid:pk>/repost/", v.RepostAction.as_view()),
    path("users/<str:username>/follow/", v.FollowAction.as_view()),
    path("tracks/<uuid:pk>/comments/", v.Comments.as_view()),
    path("comments/<uuid:pk>/", v.CommentDetail.as_view()),
    path("feed/", v.Feed.as_view()),
    path("tracks/<uuid:pk>/share/", v.Share.as_view()),
    path("playlists/<uuid:pk>/share/", v.PlaylistShare.as_view()),
]

urlpatterns += [
    path("users/<str:username>/activity/", v.UserActivity.as_view()),
    path("users/<str:username>/followers/", v.FollowList.as_view()),
    path("users/<str:username>/following/", v.FollowingList.as_view()),
    path("me/likes/", v.MyLikes.as_view()),
    path("me/reposts/", v.MyReposts.as_view()),
]


urlpatterns += [
    path("me/notification-preferences/", n.NotificationPreferences.as_view()),
    path("notifications/", n.NotificationList.as_view()),
    path("notifications/unread-count/", n.UnreadCount.as_view()),
    path("notifications/read/", n.BulkRead.as_view()),
    path("notifications/read-all/", n.ReadAll.as_view()),
    path("notifications/<uuid:pk>/", n.ReadNotification.as_view()),
]
