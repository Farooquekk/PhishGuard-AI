from django.contrib import admin

from .models import MissionClaim, Submission, UserCategoryStats, UserStreak


@admin.register(Submission)
class SubmissionAdmin(admin.ModelAdmin):
    list_display = ("user", "scenario", "verdict", "verdict_correct", "total_score", "graded_by", "xp_awarded", "submitted_at")
    list_filter = ("verdict_correct", "graded_by")
    search_fields = ("user__username",)


admin.site.register(UserCategoryStats)
admin.site.register(UserStreak)
admin.site.register(MissionClaim)
