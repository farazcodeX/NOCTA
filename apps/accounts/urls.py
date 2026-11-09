from django.urls import path

from . import views as v

urlpatterns = [
    path("auth/" + p + "/", cls.as_view())
    for p, cls in [
        ("register", v.Register),
        ("login", v.Login),
        ("refresh", v.Refresh),
        ("logout", v.Logout),
        ("logout-current", v.LogoutCurrent),
        ("logout-all", v.LogoutAll),
        ("password-reset", v.ChallengeRequest),
        ("password-reset/confirm", v.ChallengeConfirm),
        ("verification", v.VerifyRequest),
        ("verification/confirm", v.VerifyConfirm),
        ("verification/resend", v.VerifyRequest),
        ("deactivate", v.Deactivate),
    ]
]
urlpatterns += [
    path("me/", v.Me.as_view()),
    path("me/sessions/", v.Sessions.as_view()),
    path("me/sessions/<uuid:pk>/", v.SessionDetail.as_view()),
    path("users/", v.Users.as_view()),
    path("users/<str:username>/", v.UserDetail.as_view()),
]
