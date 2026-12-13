from django.contrib import admin

from .models import Scenario, ScenarioTemplate


@admin.register(Scenario)
class ScenarioAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "scenario_type", "verdict", "difficulty", "generation_source", "model_name", "created_at")
    list_filter = ("scenario_type", "verdict", "generation_source", "difficulty")
    search_fields = ("user__username",)
    readonly_fields = ("content", "answer_key")


@admin.register(ScenarioTemplate)
class ScenarioTemplateAdmin(admin.ModelAdmin):
    list_display = ("id", "scenario_type", "difficulty", "verdict", "served_count", "model_name", "created_at")
    list_filter = ("scenario_type", "verdict", "difficulty")
