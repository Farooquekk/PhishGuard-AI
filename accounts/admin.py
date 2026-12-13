from django.contrib import admin

from .models import UserProfile


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "industry", "research_opt_in", "show_on_leaderboard", "cohort")
    list_filter = ("industry", "research_opt_in", "cohort")
    search_fields = ("user__username",)
