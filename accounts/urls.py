from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("login/", views.PGLoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("signup/", views.signup_view, name="signup"),
    path("check-username/", views.check_username, name="check_username"),
    path("settings/", views.settings_view, name="settings"),
    path("guide/", views.guide_view, name="guide"),
    path("privacy/", views.privacy_view, name="privacy"),
]
