from django.urls import path

from . import views

app_name = "scenarios"

urlpatterns = [
    path("", views.home, name="landing"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("start/<str:type_key>/", views.start_scenario, name="start"),
    path("attempt/<int:scenario_id>/", views.attempt_scenario, name="attempt"),
    path("try/", views.try_incident, name="try"),
    path("try/submit/", views.try_submit, name="try_submit"),
]
