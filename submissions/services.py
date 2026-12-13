"""Submission pipeline: grade, store, update stats/streak/XP/mission, all in one transaction."""
import logging

from django.db import IntegrityError, transaction
from django.utils import timezone

from ai_engine.grader import grade
from ai_engine.scenario_types import SCENARIO_TYPES, TYPE_BY_ID, categories_for
from scenarios.models import Scenario
from . import progress
from .models import Submission, UserCategoryStats, UserStreak

logger = logging.getLogger(__name__)
STREAK_THRESHOLD = 70


def parse_post(scenario: Scenario, post) -> dict:
    cats = categories_for(scenario.scenario_type)
    verdict = post.get("verdict", "")
    if verdict not in ("phishing", "legitimate"):
        verdict = ""
    flagged = [c for c in cats if post.get(f"flag_{c}") == "on"] if verdict == "phishing" else []
    reasoning = {c: (post.get(f"reason_{c}", "") or "").strip()[:400] for c in flagged}
    if verdict == "legitimate":
        reasoning["_legit_note"] = (post.get("legit_note", "") or "").strip()[:400]
    confidence = post.get("confidence", "medium")
    if confidence not in ("low", "medium", "high"):
        confidence = "medium"
    return {"verdict": verdict, "flagged": flagged, "reasoning": reasoning, "confidence": confidence}


def update_category_stats(user, result):
    seen = result["correct_with_reasoning"] + result["correct_no_reasoning"] + result["missed"]
    for category in seen:
        stats, _ = UserCategoryStats.objects.get_or_create(user=user, category=category)
        stats.attempts += 1
        if category in result["missed"]:
            stats.missed_count += 1
        stats.save()
    for category in result["false_positives"]:
        stats, _ = UserCategoryStats.objects.get_or_create(user=user, category=category)
        stats.false_alarm_count += 1
        stats.save()


def update_streak(user, total_score):
    streak, _ = UserStreak.objects.get_or_create(user=user)
    if total_score >= STREAK_THRESHOLD:
        streak.current_streak += 1
        streak.best_streak = max(streak.best_streak, streak.current_streak)
    else:
        streak.current_streak = 0
    streak.save()
    return streak


def submit(user, scenario: Scenario, post):
    """
    Returns (submission, created, new_claim). `created` is False when the scenario
    already had a submission (double click, retry or two tabs).
    """
    data = parse_post(scenario, post)
    if not data["verdict"]:
        raise ValueError("verdict_required")

    # Grade outside the transaction: it may call Gemini and must not hold a DB lock.
    result = grade(scenario.answer_key, data["verdict"], data["flagged"], data["reasoning"], data["confidence"])
    elapsed = (timezone.now() - scenario.created_at).total_seconds()

    try:
        with transaction.atomic():
            locked = Scenario.objects.select_for_update().get(pk=scenario.pk)
            existing = Submission.objects.filter(scenario=locked).first()
            if existing:
                return existing, False, None
            xp = progress.xp_for(result["total_score"], locked.difficulty, result["verdict_correct"])
            sub = Submission.objects.create(
                user=user, scenario=locked, flagged_categories=data["flagged"],
                reasoning_by_flag=data["reasoning"], score_percent=result["score_percent"],
                correct_with_reasoning=result["correct_with_reasoning"],
                correct_no_reasoning=result["correct_no_reasoning"], missed=result["missed"],
                false_positives=result["false_positives"], feedback_by_flag=result["feedback_by_flag"],
                overall_feedback=result["overall_feedback"], time_taken_seconds=elapsed,
                total_score=result["total_score"], verdict=data["verdict"],
                verdict_correct=result["verdict_correct"], confidence=data["confidence"],
                graded_by=result["graded_by"], components=result["components"],
                reasoning_ratings=result["reasoning_ratings"], xp_awarded=xp)
            update_category_stats(user, result)
            update_streak(user, result["total_score"])
            claim = progress.claim_if_complete(user)
    except IntegrityError:
        return Submission.objects.get(scenario=scenario), False, None
    return sub, True, claim


# ---- queries used by the dashboard and the sidebar --------------------------------
def best_by_type(user) -> dict:
    out = {}
    for s in Submission.objects.filter(user=user).select_related("scenario"):
        t = s.scenario.scenario_type
        if t not in out or s.total_score > out[t]:
            out[t] = s.total_score
    return out


def get_weakest_category(user, type_id=None):
    """Most-missed red flag, optionally limited to categories valid for one attack type."""
    allowed = set(categories_for(type_id)) if type_id else None
    weakest, worst = None, 0.0
    for s in UserCategoryStats.objects.filter(user=user, attempts__gte=2):
        if allowed is not None and s.category not in allowed:
            continue
        if s.miss_rate > worst:
            weakest, worst = s.category, s.miss_rate
    return weakest


def least_cleared_type(user):
    best = best_by_type(user)
    order = [v["id"] for v in SCENARIO_TYPES.values()]
    return min(order, key=lambda t: (best.get(t, -1), order.index(t)))
