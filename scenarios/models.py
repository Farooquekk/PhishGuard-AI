from django.contrib.auth.models import User
from django.db import models


class Scenario(models.Model):
    """
    One incident served to one user. The answer_key stays server-side and is only
    rendered after the player has submitted.
    """

    SCENARIO_TYPE_CHOICES = [
        ("email", "Email Phishing"),
        ("voice_transcript", "Voice-Based Phishing"),
        ("deepfake_sim", "Deepfake Simulation"),
        ("qr_code", "QR Code Phishing"),
        ("social_media", "Angler / Social Media Phishing"),
    ]
    SOURCE_CHOICES = [("gemini", "Gemini (live)"), ("pool", "Pre-generated pool"), ("demo", "Built-in offline bank")]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="scenarios")
    scenario_type = models.CharField(max_length=32, choices=SCENARIO_TYPE_CHOICES)
    persona = models.CharField(max_length=64)
    content = models.JSONField()
    answer_key = models.JSONField()
    used_fallback_model = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    # Provenance: what produced this incident (needed to keep research data clean)
    difficulty = models.PositiveSmallIntegerField(default=1)
    verdict = models.CharField(max_length=12, default="phishing", db_index=True)
    generation_source = models.CharField(max_length=10, choices=SOURCE_CHOICES, default="demo")
    model_name = models.CharField(max_length=80, blank=True)
    prompt_version = models.CharField(max_length=16, blank=True)
    latency_ms = models.PositiveIntegerField(default=0)
    content_hash = models.CharField(max_length=40, blank=True, db_index=True)

    class Meta:
        indexes = [models.Index(fields=["user", "-created_at"])]

    def __str__(self):
        return f"{self.scenario_type} ({self.verdict}) for {self.user.username} ({self.created_at:%Y-%m-%d})"


class ScenarioTemplate(models.Model):
    """A pre-generated incident waiting in the pool (served to many users, one copy each)."""

    scenario_type = models.CharField(max_length=32, db_index=True)
    difficulty = models.PositiveSmallIntegerField(default=1)
    verdict = models.CharField(max_length=12, default="phishing")
    content = models.JSONField()
    answer_key = models.JSONField()
    content_hash = models.CharField(max_length=40, unique=True)
    model_name = models.CharField(max_length=80, blank=True)
    prompt_version = models.CharField(max_length=16, blank=True)
    served_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["scenario_type", "difficulty", "verdict"])]

    def __str__(self):
        return f"pool:{self.scenario_type}/d{self.difficulty}/{self.verdict} ({self.served_count} served)"
