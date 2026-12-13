from django.contrib import admin

from .models import KnowledgeQuestion, KnowledgeResponse, PreTestConfidence, QuestionnaireResponse


@admin.register(KnowledgeQuestion)
class KnowledgeQuestionAdmin(admin.ModelAdmin):
    list_display = ("id", "attack_type", "order", "correct_option", "question_text")
    list_filter = ("attack_type",)


@admin.register(KnowledgeResponse)
class KnowledgeResponseAdmin(admin.ModelAdmin):
    list_display = ("user", "question", "phase", "is_correct", "answered_at")
    list_filter = ("phase", "is_correct", "question__attack_type")
    search_fields = ("user__username",)


@admin.register(QuestionnaireResponse)
class QuestionnaireResponseAdmin(admin.ModelAdmin):
    list_display = ("user", "confidence_before", "confidence_after", "likelihood_to_recommend", "submitted_at")
    search_fields = ("user__username",)


admin.site.register(PreTestConfidence)
