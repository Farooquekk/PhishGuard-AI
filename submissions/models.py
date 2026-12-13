from django.db import models
from django.contrib.auth.models import User

from scenarios.models import Scenario


class Submission(models.Model):
    """
    A user's graded attempt at one Scenario. Stores the AI Grader's full
    structured output, so this table is also the raw dataset your research
    analysis will run against later.

    time_taken_seconds and total_score exist for fair, anti-spam leaderboard
    ranking - see submissions/services.py:compute_total_score for the
    formula. total_score is computed once at submission time and stored
    (not recalculated on every leaderboard view) for performance.
    """

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="submissions")
    scenario = models.OneToOneField(Scenario, on_delete=models.CASCADE, related_name="submission")

    flagged_categories = models.JSONField(default=list)
    reasoning_by_flag = models.JSONField(default=dict)

    score_percent = models.FloatField()
    correct_with_reasoning = models.JSONField(default=list)
    correct_no_reasoning = models.JSONField(default=list)
    missed = models.JSONField(default=list)
    false_positives = models.JSONField(default=list)
    feedback_by_flag = models.JSONField(default=dict)
    overall_feedback = models.TextField(blank=True)

    time_taken_seconds = models.FloatField(default=0)
    total_score = models.FloatField(default=0, db_index=True)

    # Verdict step, provenance and progress
    verdict = models.CharField(max_length=12, blank=True)          # what the player called it
    verdict_correct = models.BooleanField(default=False)
    confidence = models.CharField(max_length=8, blank=True)
    graded_by = models.CharField(max_length=12, default="code")    # code | code+llm
    components = models.JSONField(default=dict)
    reasoning_ratings = models.JSONField(default=dict)
    xp_awarded = models.PositiveIntegerField(default=0)

    submitted_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} - {self.scenario.scenario_type} - {self.score_percent}%"


class UserCategoryStats(models.Model):
    """
    Per-user, per-red-flag-category running stats. Feeds the adaptive
    difficulty logic (which category to weight in the next generated
    scenario) and is also useful directly for the research analysis
    (which red-flag types are hardest across the whole user base).
    """

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="category_stats")
    category = models.CharField(max_length=64)
    attempts = models.PositiveIntegerField(default=0)
    missed_count = models.PositiveIntegerField(default=0)
    false_alarm_count = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = ("user", "category")

    @property
    def miss_rate(self):
        return self.missed_count / self.attempts if self.attempts else 0

    def __str__(self):
        return f"{self.user.username} / {self.category}: {self.missed_count}/{self.attempts} missed"


class UserStreak(models.Model):
    """
    Tracks consecutive high-scoring submissions (total_score >= 70) for the
    streak-tracking gamification feature. One row per user.
    """

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="streak")
    current_streak = models.PositiveIntegerField(default=0)
    best_streak = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username}: current {self.current_streak}, best {self.best_streak}"


class MissionClaim(models.Model):
    """A completed daily mission. One per user per day."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="mission_claims")
    day = models.DateField()
    mission_key = models.CharField(max_length=32)
    xp = models.PositiveIntegerField(default=0)
    claimed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "day")

    def __str__(self):
        return f"{self.user.username} {self.day} {self.mission_key}"
