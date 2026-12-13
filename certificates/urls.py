from django.urls import path

from . import views

app_name = "certificates"

urlpatterns = [
    path("", views.status, name="status"),
    path("download/", views.download, name="download"),
    path("verify/<str:code>/", views.verify, name="verify"),
]
