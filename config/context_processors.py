"""Feeds the sidebar: rank/XP, streak and the attack type to practise next."""
from ai_engine.scenario_types import KEY_BY_ID, TYPE_BY_ID, TYPE_SHORT


def hud(request):
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return {}
    try:
        from submissions import progress
        from submissions.services import least_cleared_type
        xp = progress.total_xp(user)
        nxt = least_cleared_type(user)
        profile = getattr(user, "profile", None)
        return {
            "hud_rank": progress.rank_for(xp),
            "hud_streak": getattr(getattr(user, "streak", None), "current_streak", 0),
            "hud_next_type": {"id": nxt, "key": KEY_BY_ID[nxt], "label": TYPE_SHORT[nxt]},
            "hud_is_instructor": user.is_staff or user.groups.filter(name="Instructors").exists(),
            "hud_avatar": profile.avatar.url if profile and profile.avatar else "",
        }
    except Exception:  # the sidebar must never break a page
        return {}
