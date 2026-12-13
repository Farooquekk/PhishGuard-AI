from django.contrib.auth.models import User
from django.db import models

from ai_engine.scenario_types import PERSONAS


class UserProfile(models.Model):
    """Optional details and privacy choices that auth.User does not hold."""

    INDUSTRY_CHOICES = [
        ("education", "Education"), ("healthcare", "Healthcare"), ("corporate", "Corporate / Enterprise"),
        ("technology", "Technology"), ("finance", "Finance"), ("other", "Other"),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    industry = models.CharField(max_length=20, choices=INDUSTRY_CHOICES, blank=True)
    persona = models.CharField(max_length=20, choices=[(k, v) for k, v in PERSONAS.items()], default="general")
    avatar = models.ImageField(upload_to="avatars/", blank=True, null=True)

    # Privacy and research choices
    consented_at = models.DateTimeField(null=True, blank=True)
    research_opt_in = models.BooleanField(default=False,
                                          help_text="Anonymised results may be used in the research study")
    show_on_leaderboard = models.BooleanField(default=True)
    cohort = models.ForeignKey("analytics.Cohort", null=True, blank=True, on_delete=models.SET_NULL,
                               related_name="members")

    def __str__(self):
        return f"Profile for {self.user.username}"
