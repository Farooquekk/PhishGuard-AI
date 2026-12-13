from django.urls import path

from . import views

app_name = "submissions"

urlpatterns = [
    path("submit/<int:scenario_id>/", views.submit_scenario, name="submit"),
    path("feedback/<int:scenario_id>/", views.feedback, name="feedback"),
    path("analyst/<int:scenario_id>/", views.ask_analyst, name="analyst"),
]
