"""
The Attacker: writes one training scenario (phishing or genuine) with a hidden
answer key, grounded in retrieved training cards (RAG), then validates it.
Validation failure triggers one retry that tells the model what was wrong.
"""
import json
import logging
import random

from django.conf import settings

from .llm_client import LLMError, call_llm
from .scenario_types import (CATEGORY_LABELS, DIFFICULTY_NOTES, PERSONAS, SCENARIO_TYPES,
                             TYPE_BY_ID, categories_for)
from .validator import ScenarioValidationError, validate_scenario

logger = logging.getLogger(__name__)
PROMPT_VERSION = "p3.0"


def _card_block(cards):
    if not cards:
        return "(no reference cards available)"
    return "\n".join(f"- [{c['cid']}] {c['title']}: {c['text']}" for c in cards)


def _system_prompt(spec, difficulty, verdict, cards):
    cats = "\n".join(f"  - {c}: {CATEGORY_LABELS[c]}" for c in spec["red_flag_categories"])
    if verdict == "phishing":
        mode = (
            "Write a PHISHING message. Include between 2 and 5 red flags, chosen ONLY from the "
            "valid categories below. Every red flag you list must be genuinely present in the "
            "content, and evidence_by_flag must quote or point to the exact detail "
            "(for example the exact sender address, phrase, URL or timestamp)."
        )
        key_shape = (
            '"answer_key": {"verdict": "phishing", "red_flags_present": ["<category>", ...], '
            '"explanation_by_flag": {"<category>": "<one sentence: why it is a red flag>"}, '
            '"evidence_by_flag": {"<category>": "<the exact detail in the content>"}}'
        )
    else:
        mode = (
            "Write a GENUINE, harmless, legitimate message of this type. It must contain NO real red "
            "flags: the sender, link and request are all consistent and verifiable. It may be "
            "slightly urgent or automated in a normal way (for example a real password-reset the "
            "recipient asked for) so that careless 'flag everything' behaviour is wrong."
        )
        key_shape = (
            '"answer_key": {"verdict": "legitimate", "red_flags_present": [], '
            '"legit_explanation": "<why this is safe, one or two sentences>", '
            '"trust_signals": ["<short reason it can be trusted>", ...]}'
        )
    return f"""You write content for a defensive security-awareness training app. Everything you write is
shown only inside a sandboxed training exercise and teaches people to recognise social engineering.

Scenario type: {spec['label']}
Difficulty {difficulty}/3. {DIFFICULTY_NOTES[difficulty]}
{mode}

Safety rules: use only FICTIONAL organisations and people. Every URL must use a fictional, non-routable
domain ending in .example or .test. Never include real phone numbers (use 555-01xx style numbers), real
people, or working malicious links. No malware instructions.

Valid red flag categories for this type:
{cats}

Reference training cards (use them to make the scenario accurate and to explain the flags):
{_card_block(cards)}

Return ONLY a JSON object, no markdown, in exactly this shape:
{{"content": {{ {spec['content_fields']} }}, {key_shape}}}"""


def _user_prompt(persona_text, adaptive_hint, problems=None):
    parts = [f"Target person: {persona_text}."]
    if adaptive_hint:
        parts.append(f'This person keeps missing the "{adaptive_hint}" red flag. Make it clearly '
                     "present in this scenario (only if it is a valid category above).")
    parts.append("Make the content specific, realistic and varied. Do not reuse generic names like 'John Smith'.")
    if problems:
        parts.append("Your previous attempt was rejected for these reasons, fix them: "
                     + "; ".join(problems[:6]))
    return "\n".join(parts)


def pick_difficulty(user_level: float | None = None) -> int:
    """Difficulty follows the player's recent average (0-100); beginners start easy."""
    if user_level is None:
        return 1
    if user_level >= 80:
        return 3
    if user_level >= 55:
        return 2
    return 1


def choose_verdict(legit_rate: float | None = None) -> str:
    rate = settings.PG_LEGIT_RATE if legit_rate is None else legit_rate
    return "legitimate" if random.random() < rate else "phishing"


def generate_scenario(type_key: str, persona_key: str = "general", difficulty: int = 1,
                      verdict: str | None = None, adaptive_hint: str | None = None) -> dict:
    """
    Returns {"scenario_type", "persona", "content", "answer_key", "difficulty",
             "model", "used_fallback", "latency_ms", "prompt_version"}.
    Raises LLMError (including LLMUnavailable) when the model cannot deliver.
    """
    spec = SCENARIO_TYPES.get(type_key)
    if not spec:
        raise ValueError(f"Unknown scenario type key: {type_key}")
    type_id = spec["id"]
    verdict = verdict or choose_verdict()
    difficulty = max(1, min(3, int(difficulty)))
    persona_text = PERSONAS.get(persona_key, PERSONAS["general"])
    if adaptive_hint and adaptive_hint not in categories_for(type_id):
        adaptive_hint = None  # a hint from another attack type would contradict this prompt

    cards = []
    if settings.RAG_ENABLED:
        try:
            from knowledge.retriever import retrieve
            wanted = [adaptive_hint] if adaptive_hint else []
            cards = retrieve(type_id, query=f"{spec['label']} {persona_text}", categories=wanted, k=4)
        except Exception:  # retrieval must never block scenario generation
            logger.exception("RAG retrieval failed; continuing without cards")

    system_prompt = _system_prompt(spec, difficulty, verdict, cards)
    problems = None
    last_error = None
    for attempt in range(2):
        result = call_llm(system_prompt, _user_prompt(persona_text, adaptive_hint, problems),
                          temperature=0.85 if attempt == 0 else 0.5, max_tokens=2600)
        try:
            cleaned = validate_scenario(type_id, result["data"], verdict)
        except ScenarioValidationError as exc:
            problems, last_error = exc.problems, exc
            logger.warning("Scenario failed validation (attempt %s): %s", attempt + 1, exc)
            continue
        cleaned["answer_key"]["sources"] = [c["cid"] for c in cards]
        cleaned["answer_key"]["difficulty"] = difficulty
        return {
            "scenario_type": type_id, "persona": persona_key,
            "content": cleaned["content"], "answer_key": cleaned["answer_key"],
            "difficulty": difficulty, "model": result["model"],
            "used_fallback": result["used_fallback"], "latency_ms": result["latency_ms"],
            "prompt_version": PROMPT_VERSION,
        }
    raise LLMError(f"model output failed validation twice: {last_error}")
