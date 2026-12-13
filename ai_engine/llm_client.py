"""
Gemini-only LLM client.

* One provider (Google Gemini), two models: GEMINI_MODEL (primary) and
  GEMINI_FALLBACK_MODEL (used only when the primary is rate-limited, retired or
  failing; it has its own quota bucket).
* The API key travels in the `x-goog-api-key` header, never in the URL, and
  network errors are re-raised without the URL, so the key cannot leak into logs.
* A rejected model name (HTTP 400/404 about the model) raises ModelConfigError
  and is logged at ERROR level, so a retired model can never fail silently again.
* A small circuit breaker stops hammering the API after repeated failures.
"""
import json
import logging
import re
import time

import requests
from django.conf import settings
from django.core.cache import cache

from .rate_limiter import RateLimiter, RetryableError, SlotUnavailable, with_retry

logger = logging.getLogger(__name__)

API_ROOT = "https://generativelanguage.googleapis.com/v1beta/models"
TIMEOUT_SECONDS = 25
BREAKER_KEY = "pg:llm:breaker_until"
FAIL_KEY = "pg:llm:consecutive_failures"
BREAKER_THRESHOLD = 4
BREAKER_SECONDS = 45


class LLMError(Exception):
    """Base class: anything that stops us getting a usable model answer."""


class LLMUnavailable(LLMError):
    """No key, quota used up, circuit open, or both models failed."""


class ModelConfigError(LLMError):
    """The model name or API key is wrong. Needs a human to fix the config."""


_limiters: dict[str, RateLimiter] = {}


def _limiter(model: str) -> RateLimiter:
    lim = _limiters.get(model)
    if lim is None:
        lim = _limiters[model] = RateLimiter(settings.GEMINI_RPM, settings.GEMINI_DAILY_CAP)
    else:
        lim.reconfigure(settings.GEMINI_RPM, settings.GEMINI_DAILY_CAP)
    return lim


def usage_snapshot() -> dict:
    return {m: lim.usage() for m, lim in _limiters.items()}


def _extract_json(text: str) -> dict:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.I)
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start == -1 or end <= start:
            raise LLMError("model did not return JSON")
        try:
            parsed = json.loads(cleaned[start:end + 1])
        except json.JSONDecodeError as exc:
            raise LLMError("model returned malformed JSON") from exc
    if not isinstance(parsed, dict):
        raise LLMError("model JSON was not an object")
    return parsed


def _call_model(model: str, system_prompt: str, user_prompt: str,
                temperature: float, max_tokens: int) -> str:
    key = settings.GEMINI_API_KEY
    if not key:
        raise LLMUnavailable("GEMINI_API_KEY is not set")

    payload = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": max_tokens,
            "responseMimeType": "application/json",
        },
    }

    def attempt():
        try:
            _limiter(model).wait_for_slot()
        except SlotUnavailable as exc:
            raise LLMUnavailable(f"{model}: {exc}") from None
        try:
            resp = requests.post(
                f"{API_ROOT}/{model}:generateContent",
                headers={"Content-Type": "application/json", "x-goog-api-key": key},
                json=payload,
                timeout=TIMEOUT_SECONDS,
            )
        except requests.RequestException as exc:  # never include the URL
            raise RetryableError(599, f"network error: {type(exc).__name__}") from None

        if resp.status_code in (401, 403):
            raise ModelConfigError(f"Gemini rejected the API key (HTTP {resp.status_code})")
        if resp.status_code in (400, 404):
            body = resp.text[:300].replace(key, "***")
            raise ModelConfigError(f"Gemini rejected the request for model '{model}' "
                                   f"(HTTP {resp.status_code}): {body}")
        if not resp.ok:
            retry_after = resp.headers.get("Retry-After")
            raise RetryableError(resp.status_code, f"Gemini HTTP {resp.status_code}",
                                 retry_after=float(retry_after) if (retry_after or "").replace(".", "", 1).isdigit() else None)
        data = resp.json()
        if data.get("promptFeedback", {}).get("blockReason"):
            raise LLMError(f"prompt blocked: {data['promptFeedback']['blockReason']}")
        cands = data.get("candidates") or []
        if not cands:
            raise LLMError("no candidates returned")
        parts = (cands[0].get("content") or {}).get("parts") or []
        text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
        if not text.strip():
            raise LLMError(f"empty response (finishReason={cands[0].get('finishReason')})")
        return text

    return with_retry(attempt)


def _breaker_open() -> bool:
    return (cache.get(BREAKER_KEY) or 0) > time.time()


def _record(success: bool):
    if success:
        cache.set(FAIL_KEY, 0, 600)
        return
    n = (cache.get(FAIL_KEY) or 0) + 1
    cache.set(FAIL_KEY, n, 600)
    if n >= BREAKER_THRESHOLD:
        cache.set(BREAKER_KEY, time.time() + BREAKER_SECONDS, BREAKER_SECONDS + 5)
        logger.error("LLM circuit breaker opened for %ss after %s consecutive failures",
                     BREAKER_SECONDS, n)


def call_llm(system_prompt: str, user_prompt: str, temperature: float = 0.7,
             max_tokens: int = 2048) -> dict:
    """
    Returns {"data": dict, "model": str, "used_fallback": bool, "latency_ms": int}.
    Raises LLMUnavailable if nothing usable could be obtained.
    """
    if not settings.GEMINI_API_KEY:
        raise LLMUnavailable("GEMINI_API_KEY is not set")
    if _breaker_open():
        raise LLMUnavailable("circuit breaker open after repeated failures")

    models = [settings.GEMINI_MODEL]
    if settings.GEMINI_FALLBACK_MODEL and settings.GEMINI_FALLBACK_MODEL != settings.GEMINI_MODEL:
        models.append(settings.GEMINI_FALLBACK_MODEL)

    errors = []
    for index, model in enumerate(models):
        started = time.monotonic()
        try:
            text = _call_model(model, system_prompt, user_prompt, temperature, max_tokens)
            data = _extract_json(text)
            _record(True)
            return {"data": data, "model": model, "used_fallback": index > 0,
                    "latency_ms": int((time.monotonic() - started) * 1000)}
        except ModelConfigError as exc:
            logger.error("LLM CONFIG ERROR (model=%s): %s", model, exc)
            errors.append(str(exc))
        except (LLMError, RetryableError) as exc:
            logger.warning("LLM call failed (model=%s): %s", model, exc)
            errors.append(f"{model}: {exc}")
    _record(False)
    raise LLMUnavailable("; ".join(errors) or "unknown failure")


def check_connection() -> list[dict]:
    """Tiny live probe of each configured model. Used by `manage.py check_llm`."""
    results = []
    models = [settings.GEMINI_MODEL]
    if settings.GEMINI_FALLBACK_MODEL and settings.GEMINI_FALLBACK_MODEL != settings.GEMINI_MODEL:
        models.append(settings.GEMINI_FALLBACK_MODEL)
    for model in models:
        started = time.monotonic()
        try:
            text = _call_model(model, "Reply with JSON only.", 'Return {"ok": true}', 0.0, 64)
            _extract_json(text)
            results.append({"model": model, "ok": True,
                            "latency_ms": int((time.monotonic() - started) * 1000), "error": ""})
        except Exception as exc:  # noqa: BLE001 - report everything
            results.append({"model": model, "ok": False, "latency_ms": 0, "error": str(exc)})
    return results
