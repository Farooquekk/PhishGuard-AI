from django.db import models
from django.contrib.auth.models import User


class KnowledgeQuestion(models.Model):
    """
    Fixed, hand-written multiple choice questions used for the pre-test and
    post-test knowledge assessment. These are NOT AI-generated - they must
    stay identical across all users and across time for the pre/post
    comparison to be scientifically valid. 2 questions per attack type = 10
    total, covering all 5 categories the platform trains on.
    """

    ATTACK_TYPE_CHOICES = [
        ("email", "Email Phishing"),
        ("voice_transcript", "Voice-Based Phishing"),
        ("deepfake_sim", "Deepfake Simulation"),
        ("qr_code", "QR Code Phishing"),
        ("social_media", "Angler / Social Media Phishing"),
    ]

    attack_type = models.CharField(max_length=32, choices=ATTACK_TYPE_CHOICES)
    order = models.PositiveSmallIntegerField(default=0)
    question_text = models.TextField()
    option_a = models.CharField(max_length=255)
    option_b = models.CharField(max_length=255)
    option_c = models.CharField(max_length=255)
    option_d = models.CharField(max_length=255)
    correct_option = models.CharField(max_length=1, choices=[("a", "A"), ("b", "B"), ("c", "C"), ("d", "D")])
    explanation = models.TextField(blank=True)

    class Meta:
        ordering = ["attack_type", "order"]

    def __str__(self):
        return f"[{self.attack_type}] {self.question_text[:60]}"


class KnowledgeResponse(models.Model):
    """
    One user's answer to one KnowledgeQuestion, tagged by phase. The same
    question is answered twice per user (pre and post) - the delta between
    phases is the core quantitative result for the research paper: does
    score improve after using the platform.
    """

    PHASE_CHOICES = [("pre", "Pre-Test"), ("post", "Post-Test")]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="knowledge_responses")
    question = models.ForeignKey(KnowledgeQuestion, on_delete=models.CASCADE, related_name="responses")
    phase = models.CharField(max_length=4, choices=PHASE_CHOICES)
    selected_option = models.CharField(max_length=1, choices=[("a", "A"), ("b", "B"), ("c", "C"), ("d", "D")])
    is_correct = models.BooleanField()
    answered_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "question", "phase")

    def save(self, *args, **kwargs):
        self.is_correct = self.selected_option == self.question.correct_option
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.user.username} / {self.question_id} / {self.phase}: {'correct' if self.is_correct else 'wrong'}"


class QuestionnaireResponse(models.Model):
    """
    Post-completion attitude survey, shown once a user has finished the
    post-test knowledge assessment. Likert-style integers (1-5) plus a
    couple of short fields, so results summarize statistically (means,
    distributions) rather than needing qualitative coding.
    """

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="questionnaire_response")

    confidence_before = models.PositiveSmallIntegerField(help_text="Self-rated confidence before training, 1-5")
    confidence_after = models.PositiveSmallIntegerField(help_text="Self-rated confidence after training, 1-5")
    perceived_realism = models.PositiveSmallIntegerField(help_text="How realistic the scenarios felt, 1-5")
    feedback_usefulness = models.PositiveSmallIntegerField(help_text="How useful the instant feedback was, 1-5")
    difficulty_appropriateness = models.PositiveSmallIntegerField(help_text="Was difficulty well matched to skill, 1-5")
    engagement_level = models.PositiveSmallIntegerField(help_text="How engaging/gamified the experience felt, 1-5")
    trust_in_ai_feedback = models.PositiveSmallIntegerField(help_text="How much they trusted the AI's grading, 1-5")
    likelihood_to_apply_in_real_life = models.PositiveSmallIntegerField(help_text="Likely to use these skills for real, 1-5")
    preference_over_static_training = models.PositiveSmallIntegerField(help_text="Prefer this over traditional training, 1-5")
    likelihood_to_recommend = models.PositiveSmallIntegerField(help_text="Would recommend to a colleague/classmate, 1-5")

    HARDEST_TYPE_CHOICES = KnowledgeQuestion.ATTACK_TYPE_CHOICES
    hardest_type = models.CharField(max_length=32, choices=HARDEST_TYPE_CHOICES)
    easiest_type = models.CharField(max_length=32, choices=HARDEST_TYPE_CHOICES)

    previously_fell_for_phishing = models.BooleanField(help_text="Has the user ever fallen for a real phishing attempt before")
    additional_comments = models.TextField(blank=True)

    submitted_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Questionnaire response from {self.user.username}"


class PreTestConfidence(models.Model):
    """Self-rated confidence captured BEFORE training (avoids recall bias in the survey)."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="pre_confidence")
    confidence = models.PositiveSmallIntegerField(help_text="1-5")
    created_at = models.DateTimeField(auto_now_add=True)
