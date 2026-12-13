import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from ai_engine.analyst import answer_question
from ai_engine.scenario_types import KEY_BY_ID, TYPE_BY_ID, label_for
from knowledge.retriever import cards_by_ids, cards_for_review
from scenarios.models import Scenario
from certificates.services import issue_certificate_if_eligible
from . import progress
from .models import Submission
from .services import submit

logger = logging.getLogger(__name__)


@login_required
@require_POST
def submit_scenario(request, scenario_id):
    scenario = get_object_or_404(Scenario, id=scenario_id, user=request.user)
    try:
        submission, created, claim = submit(request.user, scenario, request.POST)
    except ValueError:
        messages.error(request, "Choose Phishing or Legitimate before you submit.")
        return redirect("scenarios:attempt", scenario_id=scenario.id)
    if created:
        try:
            issue_certificate_if_eligible(request.user)
        except Exception:  # best-effort side effect, never blocks the result
            logger.exception("Certificate issuance failed for user %s", request.user.pk)
        if claim:
            messages.success(request, f"Daily mission complete: +{claim.xp} XP.")
    return redirect("submissions:feedback", scenario_id=scenario.id)


def build_review(scenario: Scenario, submission: Submission) -> dict:
    """Everything the feedback page shows besides the raw score."""
    key = scenario.answer_key or {}
    truth = key.get("red_flags_present", [])
    rows = []
    for cat in truth:
        if cat in submission.correct_with_reasoning:
            status, tag = "caught", "Caught"
        elif cat in submission.correct_no_reasoning:
            status, tag = "caught", "Caught, add a reason next time"
        else:
            status, tag = "missed", "Missed"
        rows.append({"label": label_for(cat), "status": status, "tag": tag,
                     "explanation": key.get("explanation_by_flag", {}).get(cat, ""),
                     "evidence": key.get("evidence_by_flag", {}).get(cat, "")})
    for cat in submission.false_positives:
        rows.append({"label": label_for(cat), "status": "false", "tag": "False alarm",
                     "explanation": submission.feedback_by_flag.get(cat, ""), "evidence": ""})
    cards = cards_by_ids(key.get("sources", [])) or cards_for_review(scenario.scenario_type, truth)
    return {"rows": rows, "cards": cards, "truth_verdict": key.get("verdict", "phishing"),
            "legit_explanation": key.get("legit_explanation", ""), "trust_signals": key.get("trust_signals", [])}


def score_parts(components: dict) -> list:
    """The four score components with the points each earned."""
    spec = [("Finding red flags", "detection", 55), ("Right call", "verdict", 15),
            ("Your reasoning", "reasoning", 25), ("Honest confidence", "calibration", 5)]
    return [{"label": l, "pct": int(round(100 * components.get(k, 0))), "points": round(components.get(k, 0) * w, 1), "max": w}
            for l, k, w in spec]


@login_required
def feedback(request, scenario_id):
    scenario = get_object_or_404(Scenario, id=scenario_id, user=request.user)
    submission = get_object_or_404(Submission, scenario=scenario, user=request.user)
    review = build_review(scenario, submission)
    xp = progress.total_xp(request.user)
    return render(request, "submissions/feedback.html", {
        "scenario": scenario, "submission": submission, "review": review,
        "streak": getattr(request.user, "streak", None), "rank": progress.rank_for(xp),
        "celebrate": submission.total_score >= 85,
        "type_label": TYPE_BY_ID[scenario.scenario_type]["label"],
        "type_key": KEY_BY_ID[scenario.scenario_type],
        "parts": score_parts(submission.components),
    })


@login_required
@require_POST
def ask_analyst(request, scenario_id):
    scenario = get_object_or_404(Scenario, id=scenario_id, user=request.user)
    if not Submission.objects.filter(scenario=scenario, user=request.user).exists():
        return JsonResponse({"error": "Finish the incident first."}, status=403)
    key = f"pg:analyst:{request.user.pk}"
    used = cache.get(key, 0)
    if used >= 12:
        return JsonResponse({"error": "You have asked a lot of questions this hour. Try again later."}, status=429)
    cache.set(key, used + 1, 3600)
    cards = cards_by_ids(scenario.answer_key.get("sources", [])) or cards_for_review(
        scenario.scenario_type, scenario.answer_key.get("red_flags_present", []))
    out = answer_question(request.POST.get("question", ""), scenario.scenario_type,
                          scenario.content, scenario.answer_key, cards)
    return JsonResponse(out)
