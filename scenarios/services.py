"""
Chooses where the next incident comes from: pre-generated pool, live Gemini, or
the offline bank. Every path returns the same shape, and every incident records
its provenance so research data never mixes unknown sources.
"""
import hashlib
import json
import logging
import random

from django.conf import settings
from django.db.models import Avg, F

from ai_engine.attacker import choose_verdict, generate_scenario, pick_difficulty
from ai_engine.llm_client import LLMError
from ai_engine.scenario_types import KEY_BY_ID, SCENARIO_TYPES, TYPE_BY_ID, categories_for
from .demo_data import DEMO_SCENARIOS
from .models import Scenario, ScenarioTemplate

logger = logging.getLogger(__name__)


def content_hash(content: dict) -> str:
    return hashlib.sha1(json.dumps(content, sort_keys=True).encode()).hexdigest()


def recent_level(user, type_id):
    from submissions.models import Submission
    qs = Submission.objects.filter(user=user, scenario__scenario_type=type_id).order_by("-submitted_at")[:5]
    scores = [s.total_score for s in qs]
    return (sum(scores) / len(scores)) if scores else None


def _seen_hashes(user, type_id):
    return set(Scenario.objects.filter(user=user, scenario_type=type_id).values_list("content_hash", flat=True))


def _from_pool(user, type_id, difficulty, verdict):
    seen = _seen_hashes(user, type_id)
    qs = ScenarioTemplate.objects.filter(scenario_type=type_id, verdict=verdict).exclude(content_hash__in=seen)
    tpl = qs.filter(difficulty=difficulty).order_by("served_count", "?").first() or qs.order_by("served_count", "?").first()
    if not tpl:
        return None
    ScenarioTemplate.objects.filter(pk=tpl.pk).update(served_count=F("served_count") + 1)
    return {"content": tpl.content, "answer_key": tpl.answer_key, "difficulty": tpl.difficulty,
            "generation_source": "pool", "model_name": tpl.model_name, "prompt_version": tpl.prompt_version,
            "latency_ms": 0, "used_fallback": False}


def _from_demo(user, type_id, verdict, seen=None):
    entries = DEMO_SCENARIOS[type_id]
    matching = [e for e in entries if e["answer_key"]["verdict"] == verdict] or entries
    seen = _seen_hashes(user, type_id) if seen is None else seen
    fresh = [e for e in matching if content_hash(e["content"]) not in seen]
    entry = random.choice(fresh or matching)
    return {"content": entry["content"], "answer_key": entry["answer_key"],
            "difficulty": entry["answer_key"].get("difficulty", 1), "generation_source": "demo",
            "model_name": "offline-bank", "prompt_version": "demo", "latency_ms": 0, "used_fallback": True}


def store_in_pool(type_id, result, verdict):
    try:
        ScenarioTemplate.objects.get_or_create(
            content_hash=content_hash(result["content"]),
            defaults={"scenario_type": type_id, "difficulty": result["difficulty"], "verdict": verdict,
                      "content": result["content"], "answer_key": result["answer_key"],
                      "model_name": result.get("model", ""), "prompt_version": result.get("prompt_version", ""),
                      "served_count": 1})
    except Exception:  # pool storage is a bonus, never a reason to fail
        logger.exception("Could not store generated scenario in the pool")


def get_scenario_content(user, type_key: str, persona_key: str = "general", adaptive_hint=None) -> dict:
    spec = SCENARIO_TYPES[type_key]
    type_id = spec["id"]
    difficulty = pick_difficulty(recent_level(user, type_id))
    verdict = choose_verdict()

    out = None
    if settings.PG_POOL_AUTOFILL:
        out = _from_pool(user, type_id, difficulty, verdict)
    if out is None and settings.GEMINI_API_KEY:
        try:
            res = generate_scenario(type_key, persona_key, difficulty, verdict, adaptive_hint)
            out = {"content": res["content"], "answer_key": res["answer_key"], "difficulty": res["difficulty"],
                   "generation_source": "gemini", "model_name": res["model"],
                   "prompt_version": res["prompt_version"], "latency_ms": res["latency_ms"],
                   "used_fallback": res["used_fallback"]}
            store_in_pool(type_id, res, verdict)
        except (LLMError, ValueError) as exc:
            logger.warning("Live generation failed (%s); using the offline bank", exc)
    if out is None and not settings.PG_POOL_AUTOFILL:
        out = _from_pool(user, type_id, difficulty, verdict)
    if out is None:
        out = _from_demo(user, type_id, verdict)
    out.update(scenario_type=type_id, persona=persona_key, verdict=out["answer_key"].get("verdict", verdict))
    return out


def create_scenario(user, type_key, persona_key="general", adaptive_hint=None) -> Scenario:
    r = get_scenario_content(user, type_key, persona_key, adaptive_hint)
    return Scenario.objects.create(
        user=user, scenario_type=r["scenario_type"], persona=persona_key, content=r["content"],
        answer_key=r["answer_key"], used_fallback_model=r["used_fallback"], difficulty=r["difficulty"],
        verdict=r["verdict"], generation_source=r["generation_source"], model_name=r["model_name"],
        prompt_version=r["prompt_version"], latency_ms=r["latency_ms"], content_hash=content_hash(r["content"]))
