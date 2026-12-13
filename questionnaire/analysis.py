"""
Research analysis helpers. Run these once you have real user data to produce
the numbers for your paper's results section. Pure read-only aggregation,
no side effects.
"""

from django.contrib.auth.models import User
from django.db.models import Avg, Count, Q

from .models import KnowledgeResponse, KnowledgeQuestion, QuestionnaireResponse


def get_pre_post_score(user: User, phase: str) -> float:
    """Returns percent correct (0-100) for a user in a given phase."""
    responses = KnowledgeResponse.objects.filter(user=user, phase=phase)
    total = responses.count()
    if total == 0:
        return None
    correct = responses.filter(is_correct=True).count()
    return round((correct / total) * 100, 1)


def get_user_improvement(user: User) -> dict:
    pre = get_pre_post_score(user, "pre")
    post = get_pre_post_score(user, "post")
    return {
        "pre_score": pre,
        "post_score": post,
        "improvement": round(post - pre, 1) if pre is not None and post is not None else None,
    }


def get_aggregate_improvement() -> dict:
    """
    Across all users who have completed both phases: mean pre-score,
    mean post-score, mean improvement. This is your headline result.
    """
    users_with_both = (
        User.objects
        .filter(profile__research_opt_in=True)
        .filter(knowledge_responses__phase="pre")
        .filter(knowledge_responses__phase="post")
        .distinct()
    )

    pre_scores, post_scores = [], []
    for user in users_with_both:
        pre = get_pre_post_score(user, "pre")
        post = get_pre_post_score(user, "post")
        if pre is not None and post is not None:
            pre_scores.append(pre)
            post_scores.append(post)

    n = len(pre_scores)
    if n == 0:
        return {"n": 0}

    return {
        "n": n,
        "mean_pre_score": round(sum(pre_scores) / n, 1),
        "mean_post_score": round(sum(post_scores) / n, 1),
        "mean_improvement": round((sum(post_scores) - sum(pre_scores)) / n, 1),
    }


def get_per_category_improvement() -> dict:
    """
    Breaks the pre/post improvement down by attack type, so the paper can
    report which category showed the strongest training effect.
    """
    result = {}
    for attack_type, _ in KnowledgeQuestion.ATTACK_TYPE_CHOICES:
        pre_qs = KnowledgeResponse.objects.filter(phase="pre", question__attack_type=attack_type, user__profile__research_opt_in=True)
        post_qs = KnowledgeResponse.objects.filter(phase="post", question__attack_type=attack_type, user__profile__research_opt_in=True)

        pre_total, post_total = pre_qs.count(), post_qs.count()
        if pre_total == 0 or post_total == 0:
            continue

        pre_correct_pct = round((pre_qs.filter(is_correct=True).count() / pre_total) * 100, 1)
        post_correct_pct = round((post_qs.filter(is_correct=True).count() / post_total) * 100, 1)

        result[attack_type] = {
            "pre_correct_pct": pre_correct_pct,
            "post_correct_pct": post_correct_pct,
            "improvement": round(post_correct_pct - pre_correct_pct, 1),
        }
    return result


def get_attitude_summary() -> dict:
    """Mean score for each Likert field in the attitude questionnaire."""
    likert_fields = [
        "confidence_before", "confidence_after", "perceived_realism",
        "feedback_usefulness", "difficulty_appropriateness", "engagement_level",
        "trust_in_ai_feedback", "likelihood_to_apply_in_real_life",
        "preference_over_static_training", "likelihood_to_recommend",
    ]
    aggregates = QuestionnaireResponse.objects.filter(user__profile__research_opt_in=True).aggregate(
        **{f"avg_{field}": Avg(field) for field in likert_fields}
    )
    return {k: round(v, 2) if v is not None else None for k, v in aggregates.items()}
