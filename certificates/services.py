"""Certificate rules. A certificate is earned, not just attempted."""
import secrets

from django.conf import settings
from django.utils import timezone

from ai_engine.scenario_types import REQUIRED_TYPES_FOR_CERTIFICATE, TYPE_SHORT
from questionnaire.models import KnowledgeQuestion, KnowledgeResponse
from submissions.services import best_by_type
from .models import Certificate


def eligibility(user) -> dict:
    best = best_by_type(user)
    missing = [TYPE_SHORT[t] for t in REQUIRED_TYPES_FOR_CERTIFICATE if t not in best]
    avg = round(sum(best.get(t, 0) for t in REQUIRED_TYPES_FOR_CERTIFICATE) / len(REQUIRED_TYPES_FOR_CERTIFICATE), 1)
    profile = getattr(user, "profile", None)
    research = bool(profile and profile.research_opt_in)
    total_q = KnowledgeQuestion.objects.count()
    pre_ok = (not research) or KnowledgeResponse.objects.filter(user=user, phase="pre").count() >= total_q
    post_ok = (not research) or KnowledgeResponse.objects.filter(user=user, phase="post").count() >= total_q
    all_types = not missing
    passed = all_types and avg >= settings.PG_PASS_MARK
    return {"best": best, "missing": missing, "avg": avg, "all_types": all_types, "passed": passed,
            "pass_mark": settings.PG_PASS_MARK, "research": research, "pre_ok": pre_ok, "post_ok": post_ok,
            "eligible": passed and post_ok}


def issue_certificate_if_eligible(user):
    if hasattr(user, "certificate"):
        return user.certificate
    info = eligibility(user)
    if not info["eligible"]:
        return None
    number = f"PGA-{timezone.localdate():%Y}-{secrets.token_hex(4).upper()}"
    return Certificate.objects.create(user=user, overall_percent=info["avg"], certificate_number=number,
                                      verify_code=secrets.token_urlsafe(12))
