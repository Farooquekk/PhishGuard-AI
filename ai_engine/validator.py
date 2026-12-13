"""
Checks that a model-written scenario is complete, safe to render and consistent
with its own answer key. Nothing the model returns is trusted until it passes here.
"""
import re

from .scenario_types import TYPE_BY_ID

VERDICTS = ("phishing", "legitimate")
MAX_TEXT = 2500
MAX_SHORT = 300
CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class ScenarioValidationError(Exception):
    def __init__(self, problems):
        self.problems = list(problems)
        super().__init__("; ".join(self.problems))


def _clean_text(value, limit):
    if value is None:
        return ""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value
    if not isinstance(value, str):
        value = str(value)
    value = CONTROL_CHARS.sub("", value).strip()
    return value[:limit]


def _clean_transcript(raw, problems):
    if not isinstance(raw, list) or len(raw) < 3:
        problems.append("transcript must be a list with at least 3 turns")
        return []
    turns = []
    for turn in raw[:24]:
        if not isinstance(turn, dict) or not turn.get("line"):
            continue
        turns.append({"speaker": _clean_text(turn.get("speaker") or "Caller", 60),
                      "line": _clean_text(turn["line"], 500)})
    if len(turns) < 3:
        problems.append("transcript needs at least 3 usable turns")
    return turns


def default_headers(verdict, sender_email):
    ok = verdict == "legitimate"
    domain = sender_email.split("@")[-1] if "@" in sender_email else "unknown"
    return {
        "return_path": sender_email,
        "received_from": domain if ok else "mail-gateway.unknown-host.example",
        "spf": "pass" if ok else "fail",
        "dkim": "pass" if ok else "none",
        "dmarc": "pass" if ok else "fail",
    }


def validate_scenario(type_id: str, payload: dict, expected_verdict: str) -> dict:
    """Return {"content": ..., "answer_key": ...} cleaned, or raise ScenarioValidationError."""
    problems = []
    spec = TYPE_BY_ID[type_id]
    valid_cats = set(spec["red_flag_categories"])

    if not isinstance(payload, dict):
        raise ScenarioValidationError(["response was not a JSON object"])
    content_in = payload.get("content")
    key_in = payload.get("answer_key")
    if not isinstance(content_in, dict):
        problems.append("missing 'content' object")
    if not isinstance(key_in, dict):
        problems.append("missing 'answer_key' object")
    if problems:
        raise ScenarioValidationError(problems)

    content = {}
    for field in spec["required_fields"]:
        if field == "transcript":
            content[field] = _clean_transcript(content_in.get(field), problems)
            continue
        value = _clean_text(content_in.get(field), MAX_TEXT if field == "body" else MAX_SHORT)
        if value in ("", None):
            problems.append(f"content.{field} is empty")
        content[field] = value
    for field in spec["optional_fields"]:
        if field == "headers":
            hdr = content_in.get("headers")
            if isinstance(hdr, dict):
                content["headers"] = {k: _clean_text(hdr.get(k), 120)
                                      for k in ("return_path", "received_from", "spf", "dkim", "dmarc")
                                      if hdr.get(k) is not None}
            continue
        if field in content_in:
            content[field] = _clean_text(content_in.get(field), MAX_SHORT)
    for field in ("actual_link_url", "actual_destination_url"):
        url = content.get(field)
        if isinstance(url, str) and url and not re.match(r"^https?://[^\s]+$", url):
            problems.append(f"content.{field} must be an http(s) URL")
    if type_id == "email":
        if not content.get("headers"):
            content["headers"] = default_headers(expected_verdict, content.get("sender_email", ""))
        content.setdefault("reply_to", content.get("sender_email", ""))
        content.setdefault("attachment_name", "")
    if type_id == "social_media":
        if "verified" in content_in:
            content["verified"] = bool(content_in.get("verified")) if isinstance(content_in.get("verified"), bool) \
                else str(content_in.get("verified")).lower() == "true"

    verdict = str(key_in.get("verdict", "")).lower().strip()
    if verdict not in VERDICTS:
        problems.append("answer_key.verdict must be 'phishing' or 'legitimate'")
    elif verdict != expected_verdict:
        problems.append(f"answer_key.verdict is '{verdict}' but '{expected_verdict}' was requested")

    flags_in = key_in.get("red_flags_present", [])
    if not isinstance(flags_in, list):
        flags_in = []
    flags = []
    for flag in flags_in:
        if isinstance(flag, str) and flag in valid_cats and flag not in flags:
            flags.append(flag)
    expl_in = key_in.get("explanation_by_flag") if isinstance(key_in.get("explanation_by_flag"), dict) else {}
    evid_in = key_in.get("evidence_by_flag") if isinstance(key_in.get("evidence_by_flag"), dict) else {}

    if expected_verdict == "phishing":
        if not 2 <= len(flags) <= 5:
            problems.append("a phishing scenario needs between 2 and 5 valid red flags")
        for flag in flags:
            if not _clean_text(expl_in.get(flag), 400):
                problems.append(f"explanation_by_flag is missing '{flag}'")
            if not _clean_text(evid_in.get(flag), 300):
                problems.append(f"evidence_by_flag is missing '{flag}'")
    else:
        flags = []

    if problems:
        raise ScenarioValidationError(problems)

    answer_key = {
        "verdict": expected_verdict,
        "red_flags_present": flags,
        "explanation_by_flag": {f: _clean_text(expl_in.get(f), 400) for f in flags},
        "evidence_by_flag": {f: _clean_text(evid_in.get(f), 300) for f in flags},
        "legit_explanation": _clean_text(key_in.get("legit_explanation") or key_in.get("explanation") or "", 500)
        if expected_verdict == "legitimate" else "",
        "trust_signals": [_clean_text(s, 200) for s in (key_in.get("trust_signals") or [])[:4]
                          if isinstance(s, str)] if expected_verdict == "legitimate" else [],
    }
    return {"content": content, "answer_key": answer_key}
