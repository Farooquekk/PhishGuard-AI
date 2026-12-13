"""XP, ranks and the daily mission. All pure functions of the stored submissions."""
import datetime

from django.db.models import Count, Sum
from django.utils import timezone

from .models import MissionClaim, Submission

RANKS = [
    (0, "Recruit"), (150, "Analyst"), (500, "Hunter"),
    (1100, "Sentinel"), (2200, "Warden"), (4000, "Phish Master"),
]
MISSION_BONUS_XP = 40

MISSIONS = [
    {"key": "three_incidents", "title": "Finish three incidents", "target": 3,
     "hint": "Any attack type counts."},
    {"key": "score_80", "title": "Score 80 or more on an incident", "target": 1,
     "hint": "Take your time and explain each flag."},
    {"key": "two_types", "title": "Try two different attack types", "target": 2,
     "hint": "Pick one you have not tried recently."},
    {"key": "clean_run", "title": "Finish an incident with no false alarms", "target": 1,
     "hint": "Only flag what you can point to."},
]


def xp_for(total_score: float, difficulty: int, verdict_correct: bool) -> int:
    return int(round(total_score)) + 5 * max(1, difficulty) + (10 if verdict_correct else 0)


def rank_for(xp: int) -> dict:
    idx = 0
    for i, (floor, _) in enumerate(RANKS):
        if xp >= floor:
            idx = i
    floor, name = RANKS[idx]
    nxt = RANKS[idx + 1] if idx + 1 < len(RANKS) else None
    if nxt:
        pct = int(100 * (xp - floor) / (nxt[0] - floor))
        return {"name": name, "index": idx + 1, "of": len(RANKS), "xp": xp, "next_name": nxt[1],
                "next_at": nxt[0], "to_next": nxt[0] - xp, "pct": max(0, min(100, pct))}
    return {"name": name, "index": idx + 1, "of": len(RANKS), "xp": xp, "next_name": None,
            "next_at": None, "to_next": 0, "pct": 100}


def total_xp(user) -> int:
    a = Submission.objects.filter(user=user).aggregate(s=Sum("xp_awarded"))["s"] or 0
    b = MissionClaim.objects.filter(user=user).aggregate(s=Sum("xp"))["s"] or 0
    return int(a + b)


def today(now=None) -> datetime.date:
    return timezone.localdate(now) if now else timezone.localdate()


def _mission_for(user, day):
    return MISSIONS[(day.toordinal() + user.id) % len(MISSIONS)]


def _todays_submissions(user, day):
    start = timezone.make_aware(datetime.datetime.combine(day, datetime.time.min))
    end = start + datetime.timedelta(days=1)
    return Submission.objects.filter(user=user, submitted_at__gte=start, submitted_at__lt=end).select_related("scenario")


def daily_mission(user, day=None) -> dict:
    day = day or today()
    m = _mission_for(user, day)
    subs = list(_todays_submissions(user, day))
    key = m["key"]
    if key == "three_incidents":
        progress = len(subs)
    elif key == "score_80":
        progress = sum(1 for s in subs if s.total_score >= 80)
    elif key == "two_types":
        progress = len({s.scenario.scenario_type for s in subs})
    else:
        progress = sum(1 for s in subs if not s.false_positives and s.verdict_correct)
    claimed = MissionClaim.objects.filter(user=user, day=day).first()
    shown = min(progress, m["target"])
    return {"key": key, "title": m["title"], "hint": m["hint"], "target": m["target"],
            "progress": shown, "done": progress >= m["target"], "claimed": bool(claimed),
            "xp": MISSION_BONUS_XP, "pct": int(100 * shown / m["target"])}


def claim_if_complete(user, day=None):
    """Create today's claim once the mission is finished. Returns the claim if newly created."""
    day = day or today()
    mission = daily_mission(user, day)
    if mission["done"] and not mission["claimed"]:
        claim, created = MissionClaim.objects.get_or_create(
            user=user, day=day, defaults={"mission_key": mission["key"], "xp": MISSION_BONUS_XP})
        return claim if created else None
    return None
