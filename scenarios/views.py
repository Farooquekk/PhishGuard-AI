import datetime
import math
import random
from types import SimpleNamespace

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from ai_engine.grader import grade
from ai_engine.scenario_types import (CATEGORY_LABELS, PERSONAS, SCENARIO_TYPES, TYPE_BY_ID,
                                      TYPE_SHORT, categories_for, label_for)
from knowledge.retriever import cards_for_review
from questionnaire.models import KnowledgeResponse
from submissions import progress
from submissions.models import Submission, UserCategoryStats
from submissions.services import best_by_type, get_weakest_category, least_cleared_type
from .demo_data import DEMO_SCENARIOS
from .models import Scenario
from .services import create_scenario

TYPE_META = {
    "email": {"icon": "mail", "desc": "Inbox triage: sender, headers, links and attachments."},
    "voice_transcript": {"icon": "phone", "desc": "A phone call you did not expect. Decide before you give anything away."},
    "deepfake_sim": {"icon": "video", "desc": "A video call from someone senior. Is it really them?"},
    "qr_code": {"icon": "qr", "desc": "Scan, then read the address before you trust the page."},
    "social_media": {"icon": "chat", "desc": "A direct message from a support account you never contacted."},
}

TEMPLATES = {
    "email": "scenarios/attempt_email.html",
    "voice_transcript": "scenarios/attempt_voice.html",
    "deepfake_sim": "scenarios/attempt_deepfake.html",
    "qr_code": "scenarios/attempt_qr.html",
    "social_media": "scenarios/attempt_social.html",
}


def home(request):
    if request.user.is_authenticated:
        return redirect("scenarios:dashboard")
    return render(request, "landing.html", {"types": [
        {"id": v["id"], "label": v["label"], **TYPE_META[v["id"]]} for v in SCENARIO_TYPES.values()]})


def radar_points(scores: dict, cx=110, cy=110, r=84):
    ids = [v["id"] for v in SCENARIO_TYPES.values()]
    pts, labels, rings = [], [], []
    n = len(ids)
    for i, tid in enumerate(ids):
        ang = -math.pi / 2 + 2 * math.pi * i / n
        val = max(0.0, min(100.0, scores.get(tid, 0.0))) / 100
        pts.append(f"{cx + r * val * math.cos(ang):.1f},{cy + r * val * math.sin(ang):.1f}")
        labels.append({"x": round(cx + (r + 18) * math.cos(ang), 1), "y": round(cy + (r + 18) * math.sin(ang) + 4, 1),
                       "text": TYPE_SHORT[tid], "anchor": "middle" if abs(math.cos(ang)) < 0.3 else ("start" if math.cos(ang) > 0 else "end")})
    for frac in (0.33, 0.66, 1.0):
        rings.append(" ".join(f"{cx + r * frac * math.cos(-math.pi / 2 + 2 * math.pi * i / n):.1f},"
                              f"{cy + r * frac * math.sin(-math.pi / 2 + 2 * math.pi * i / n):.1f}" for i in range(n)))
    spokes = [(cx, cy, round(cx + r * math.cos(-math.pi / 2 + 2 * math.pi * i / n), 1),
               round(cy + r * math.sin(-math.pi / 2 + 2 * math.pi * i / n), 1)) for i in range(n)]
    return {"poly": " ".join(pts), "labels": labels, "rings": rings, "spokes": spokes}


def research_gate(user):
    """Research participants take the pre-test before training; everyone else skips it."""
    profile = getattr(user, "profile", None)
    if profile and profile.research_opt_in:
        return KnowledgeResponse.objects.filter(user=user, phase="pre").count() < 10
    return False


@login_required
def dashboard(request):
    if research_gate(request.user):
        return redirect("questionnaire:pretest")
    user = request.user
    subs = list(Submission.objects.filter(user=user).select_related("scenario").order_by("-submitted_at"))
    best = best_by_type(user)
    attempts_by_type = {}
    last_by_type = {}
    for s in subs:
        t = s.scenario.scenario_type
        attempts_by_type[t] = attempts_by_type.get(t, 0) + 1
        last_by_type.setdefault(t, s.submitted_at)
    suggested = least_cleared_type(user)
    cards = []
    for key, spec in SCENARIO_TYPES.items():
        tid = spec["id"]
        cards.append({"key": key, "id": tid, "label": spec["label"], **TYPE_META[tid],
                      "best": best.get(tid), "attempts": attempts_by_type.get(tid, 0),
                      "last": last_by_type.get(tid), "suggested": tid == suggested})
    avg = round(sum(s.total_score for s in subs[:10]) / len(subs[:10]), 1) if subs else None
    verdict_total = len(subs)
    verdict_ok = sum(1 for s in subs if s.verdict_correct)
    missed = []
    for st in UserCategoryStats.objects.filter(user=user, attempts__gte=1):
        if st.missed_count or st.false_alarm_count:
            missed.append({"label": label_for(st.category), "missed": st.missed_count,
                           "false": st.false_alarm_count, "attempts": st.attempts,
                           "rate": int(100 * st.missed_count / st.attempts) if st.attempts else 0})
    missed.sort(key=lambda m: (-m["missed"], -m["false"]))
    xp = progress.total_xp(user)
    all_done = len(best) >= 5
    profile = user.profile
    post_needed = profile.research_opt_in and KnowledgeResponse.objects.filter(user=user, phase="post").count() < 10
    return render(request, "scenarios/dashboard.html", {
        "cards": cards, "suggested": suggested, "avg": avg, "kpi_incidents": len(subs),
        "kpi_accuracy": int(100 * verdict_ok / verdict_total) if verdict_total else None,
        "streak": getattr(user, "streak", None), "rank": progress.rank_for(xp),
        "mission": progress.daily_mission(user), "radar": radar_points(best),
        "missed": missed[:5], "recent": subs[:6], "all_done": all_done, "post_needed": post_needed and all_done,
    })


@login_required
@require_http_methods(["GET", "POST"])
def start_scenario(request, type_key):
    if type_key not in SCENARIO_TYPES:
        return redirect("scenarios:dashboard")
    if request.method != "POST":
        return redirect("scenarios:dashboard")  # starting an incident is an action, not a link

    user = request.user
    cooldown_key = f"pg:start:{user.pk}"
    if cache.get(cooldown_key):
        messages.info(request, "One moment: your last incident was only just started.")
        return redirect("scenarios:dashboard")
    today_start = timezone.make_aware(datetime.datetime.combine(timezone.localdate(), datetime.time.min))
    if Scenario.objects.filter(user=user, created_at__gte=today_start).count() >= settings.PG_DAILY_INCIDENT_CAP:
        messages.warning(request, "You have reached today's incident limit. Come back tomorrow.")
        return redirect("scenarios:dashboard")
    cache.set(cooldown_key, 1, settings.PG_START_COOLDOWN_SECONDS)

    type_id = SCENARIO_TYPES[type_key]["id"]
    persona = getattr(getattr(user, "profile", None), "persona", "general")
    persona = persona if persona in PERSONAS else "general"
    scenario = create_scenario(user, type_key, persona, adaptive_hint=get_weakest_category(user, type_id))
    return redirect("scenarios:attempt", scenario_id=scenario.id)


def _attempt_context(scenario, submit_url, guest=False):
    cats = [(c, CATEGORY_LABELS.get(c, c)) for c in categories_for(scenario.scenario_type)]
    return {"scenario": scenario, "categories": cats, "submit_url": submit_url, "guest": guest,
            "type_label": TYPE_BY_ID[scenario.scenario_type]["label"]}


@login_required
def attempt_scenario(request, scenario_id):
    scenario = get_object_or_404(Scenario, id=scenario_id, user=request.user)
    if hasattr(scenario, "submission"):
        return redirect("submissions:feedback", scenario_id=scenario.id)
    return render(request, TEMPLATES[scenario.scenario_type],
                  _attempt_context(scenario, reverse("submissions:submit", args=[scenario.id])))


# ---------------------------------------------------------------- guest mode
def try_incident(request):
    """A single incident from the offline bank for visitors, with nothing saved to the database."""
    if request.user.is_authenticated:
        return redirect("scenarios:dashboard")
    wanted = request.GET.get("type")
    type_id = wanted if wanted in DEMO_SCENARIOS else random.choice(list(DEMO_SCENARIOS))
    entry = random.choice(DEMO_SCENARIOS[type_id])
    request.session["guest_incident"] = {"type": type_id, "content": entry["content"],
                                         "answer_key": entry["answer_key"]}
    scenario = SimpleNamespace(id=0, scenario_type=type_id, content=entry["content"], difficulty=1)
    return render(request, TEMPLATES[type_id], _attempt_context(scenario, reverse("scenarios:try_submit"), guest=True))


@require_POST
def try_submit(request):
    data = request.session.get("guest_incident")
    if not data:
        return redirect("scenarios:try")
    from submissions.services import parse_post
    scenario = SimpleNamespace(scenario_type=data["type"])
    parsed = parse_post(scenario, request.POST)
    if not parsed["verdict"]:
        messages.error(request, "Choose Phishing or Legitimate before you submit.")
        return redirect("scenarios:try")
    result = grade(data["answer_key"], parsed["verdict"], parsed["flagged"], parsed["reasoning"],
                   parsed["confidence"], use_llm=False)
    key = data["answer_key"]
    rows = []
    for cat in key.get("red_flags_present", []):
        caught = cat in result["correct_with_reasoning"] + result["correct_no_reasoning"]
        rows.append({"label": label_for(cat), "status": "caught" if caught else "missed",
                     "tag": "Caught" if caught else "Missed",
                     "explanation": key["explanation_by_flag"].get(cat, ""),
                     "evidence": key["evidence_by_flag"].get(cat, "")})
    for cat in result["false_positives"]:
        rows.append({"label": label_for(cat), "status": "false", "tag": "False alarm",
                     "explanation": result["feedback_by_flag"].get(cat, ""), "evidence": ""})
    review = {"rows": rows, "truth_verdict": key.get("verdict", "phishing"),
              "legit_explanation": key.get("legit_explanation", ""), "trust_signals": key.get("trust_signals", []),
              "cards": cards_for_review(data["type"], key.get("red_flags_present", []), k=3)}
    request.session.pop("guest_incident", None)
    from submissions.views import score_parts
    return render(request, "submissions/guest_result.html", {
        "result": result, "review": review, "type_label": TYPE_BY_ID[data["type"]]["label"],
        "parts": score_parts(result["components"])})
