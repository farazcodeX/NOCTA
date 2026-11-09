from django.urls import path

from . import views as v

urlpatterns = [
    path("auth/" + p + "/", cls.as_view())
    for p, cls in [
        ("register", v.Register),
        ("login", v.Login),
        ("refresh", v.Refresh),
        ("logout", v.Logout),
        ("password-reset", v.ChallengeRequest),
        ("password-reset/confirm", v.ChallengeConfirm),
        ("verification", v.VerifyRequest),
        ("verification/confirm", v.VerifyConfirm),
        ("deactivate", v.Deactivate),
    ]
]
urlpatterns += [
    path("me/", v.Me.as_view()),
    path("users/", v.Users.as_view()),
    path("users/<str:username>/", v.UserDetail.as_view()),
]
