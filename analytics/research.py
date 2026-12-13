"""Aggregations for the instructor and research views. Only research participants are included."""
import csv
import hashlib
import hmac
import io

from django.conf import settings
from django.contrib.auth.models import User
from django.db.models import Avg, Count

from ai_engine.scenario_types import TYPE_BY_ID, TYPE_SHORT, label_for
from questionnaire.models import KnowledgeResponse, QuestionnaireResponse
from submissions.models import Submission, UserCategoryStats
from scenarios.models import Scenario
from .stats import paired_summary, cronbach_alpha


def research_id(user_id: int) -> str:
    """Stable pseudonym. Not reversible without SECRET_KEY, so exports carry no identity."""
    return hmac.new(settings.SECRET_KEY.encode(), f"user:{user_id}".encode(), hashlib.sha256).hexdigest()[:12]


def participants(cohort=None):
    qs = User.objects.filter(profile__research_opt_in=True)
    if cohort:
        qs = qs.filter(profile__cohort=cohort)
    return qs


def score_pct(user, phase):
    qs = KnowledgeResponse.objects.filter(user=user, phase=phase)
    n = qs.count()
    return round(100 * qs.filter(is_correct=True).count() / n, 1) if n else None


def pre_post(cohort=None):
    pre, post = [], []
    for u in participants(cohort):
        a, b = score_pct(u, "pre"), score_pct(u, "post")
        if a is not None and b is not None:
            pre.append(a)
            post.append(b)
    return paired_summary(pre, post)


def type_performance(users):
    rows = (Submission.objects.filter(user__in=users).values("scenario__scenario_type")
            .annotate(avg=Avg("total_score"), n=Count("id")))
    out = {r["scenario__scenario_type"]: r for r in rows}
    return [{"label": TYPE_SHORT[t], "avg": round(out[t]["avg"], 1) if t in out else None,
             "n": out[t]["n"] if t in out else 0} for t in TYPE_BY_ID]


def flag_miss_rates(users, limit=8):
    agg = {}
    for s in UserCategoryStats.objects.filter(user__in=users):
        a = agg.setdefault(s.category, [0, 0, 0])
        a[0] += s.attempts
        a[1] += s.missed_count
        a[2] += s.false_alarm_count
    rows = [{"label": label_for(c), "attempts": v[0], "missed": v[1], "false": v[2],
             "rate": int(100 * v[1] / v[0]) if v[0] else 0} for c, v in agg.items() if v[0] >= 1]
    rows.sort(key=lambda r: (-r["rate"], -r["attempts"]))
    return rows[:limit]


def provenance():
    src = {r["generation_source"]: r["n"] for r in Scenario.objects.values("generation_source").annotate(n=Count("id"))}
    grd = {r["graded_by"]: r["n"] for r in Submission.objects.values("graded_by").annotate(n=Count("id"))}
    return {"generation": src, "grading": grd}


def survey_means():
    fields = ["confidence_before", "confidence_after", "perceived_realism", "feedback_usefulness",
              "difficulty_appropriateness", "engagement_level", "trust_in_ai_feedback",
              "likelihood_to_apply_in_real_life", "preference_over_static_training", "likelihood_to_recommend"]
    qs = QuestionnaireResponse.objects.filter(user__profile__research_opt_in=True)
    n = qs.count()
    if not n:
        return {"n": 0, "items": [], "alpha": None}
    means = qs.aggregate(**{f: Avg(f) for f in fields})
    rows = [list(qs.values_list(*fields)[i]) for i in range(n)]
    return {"n": n, "items": [{"name": f.replace("_", " "), "mean": round(means[f], 2)} for f in fields],
            "alpha": cronbach_alpha(rows)}


def member_rows(cohort):
    rows = []
    for u in User.objects.filter(profile__cohort=cohort).select_related("profile"):
        subs = list(Submission.objects.filter(user=u))
        best = {}
        for s in subs:
            t = s.scenario.scenario_type
            best[t] = max(best.get(t, 0), s.total_score)
        rows.append({"username": u.username, "name": u.first_name, "incidents": len(subs),
                     "types": len(best), "avg_best": round(sum(best.values()) / 5, 1) if best else 0,
                     "research": u.profile.research_opt_in,
                     "pre": score_pct(u, "pre"), "post": score_pct(u, "post"),
                     "certified": hasattr(u, "certificate")})
    rows.sort(key=lambda r: -r["avg_best"])
    return rows


# ---------------------------------------------------------------- CSV exports
def _csv(header, rows):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(header)
    w.writerows(rows)
    return buf.getvalue()


def export_submissions(cohort=None):
    users = participants(cohort)
    rows = []
    for s in Submission.objects.filter(user__in=users).select_related("scenario").order_by("submitted_at"):
        sc = s.scenario
        rows.append([research_id(s.user_id), sc.scenario_type, sc.difficulty, sc.verdict, sc.generation_source,
                     sc.model_name, sc.prompt_version, s.verdict, int(s.verdict_correct), s.confidence,
                     s.total_score, s.score_percent, round(s.time_taken_seconds, 1), s.graded_by,
                     len(s.correct_with_reasoning) + len(s.correct_no_reasoning), len(s.missed),
                     len(s.false_positives), s.components.get("reasoning", ""), s.submitted_at.isoformat()])
    return _csv(["participant", "attack_type", "difficulty", "truth_verdict", "generation_source", "model",
                 "prompt_version", "player_verdict", "verdict_correct", "confidence", "total_score",
                 "detection_percent", "seconds", "graded_by", "flags_found", "flags_missed", "false_alarms",
                 "reasoning_component", "submitted_at"], rows)


def export_knowledge(cohort=None):
    users = participants(cohort)
    rows = [[research_id(r.user_id), r.phase, r.question_id, r.question.attack_type, r.selected_option,
             int(r.is_correct), r.answered_at.isoformat()]
            for r in KnowledgeResponse.objects.filter(user__in=users).select_related("question")]
    return _csv(["participant", "phase", "question_id", "attack_type", "selected", "correct", "answered_at"], rows)


def export_survey(cohort=None):
    users = participants(cohort)
    fields = ["confidence_before", "confidence_after", "perceived_realism", "feedback_usefulness",
              "difficulty_appropriateness", "engagement_level", "trust_in_ai_feedback",
              "likelihood_to_apply_in_real_life", "preference_over_static_training", "likelihood_to_recommend",
              "hardest_type", "easiest_type", "previously_fell_for_phishing"]
    rows = []
    for q in QuestionnaireResponse.objects.filter(user__in=users):
        rows.append([research_id(q.user_id)] + [getattr(q, f) for f in fields])
    return _csv(["participant"] + fields, rows)
