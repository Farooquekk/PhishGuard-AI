from django.urls import path

from . import views

app_name = "questionnaire"

urlpatterns = [
    path("pretest/", views.pretest, name="pretest"),
    path("posttest/", views.posttest, name="posttest"),
    path("results/", views.results, name="results"),
    path("survey/", views.survey, name="survey"),
]
