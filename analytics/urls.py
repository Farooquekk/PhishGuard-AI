from django.urls import path

from . import views

app_name = "analytics"

urlpatterns = [
    path("", views.home, name="home"),
    path("cohorts/new/", views.create_cohort, name="create_cohort"),
    path("cohorts/<int:pk>/", views.cohort_detail, name="cohort"),
    path("cohorts/<int:pk>/export/<str:kind>.csv", views.cohort_export, name="cohort_export"),
    path("research/", views.research_overview, name="research"),
    path("research/export/<str:kind>.csv", views.research_export, name="research_export"),
]
