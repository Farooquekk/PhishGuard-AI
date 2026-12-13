from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Max, Sum
from django.shortcuts import render

from ai_engine.scenario_types import REQUIRED_TYPES_FOR_CERTIFICATE
from submissions.models import MissionClaim, Submission
from submissions.progress import rank_for

TOP = 20


def skill_board():
    """Average of the best score in each of the five types; a type not tried counts as 0."""
    rows = Submission.objects.values("user", "scenario__scenario_type").annotate(best=Max("total_score"))
    per_user = {}
    for r in rows:
        per_user.setdefault(r["user"], {})[r["scenario__scenario_type"]] = r["best"]
    n = len(REQUIRED_TYPES_FOR_CERTIFICATE)
    board = [{"user_id": uid, "score": round(sum(b.get(t, 0) for t in REQUIRED_TYPES_FOR_CERTIFICATE) / n, 1),
              "types": sum(1 for t in REQUIRED_TYPES_FOR_CERTIFICATE if t in b)} for uid, b in per_user.items()]
    return board


def xp_board():
    totals = {}
    for r in Submission.objects.values("user").annotate(x=Sum("xp_awarded")):
        totals[r["user"]] = totals.get(r["user"], 0) + (r["x"] or 0)
    for r in MissionClaim.objects.values("user").annotate(x=Sum("xp")):
        totals[r["user"]] = totals.get(r["user"], 0) + (r["x"] or 0)
    return [{"user_id": uid, "score": xp, "rank": rank_for(xp)["name"]} for uid, xp in totals.items()]


@login_required
def leaderboard_view(request):
    tab = "xp" if request.GET.get("tab") == "xp" else "skill"
    board = xp_board() if tab == "xp" else skill_board()
    visible = set(User.objects.filter(profile__show_on_leaderboard=True).values_list("id", flat=True))
    board = [r for r in board if r["user_id"] in visible or r["user_id"] == request.user.id]
    board.sort(key=lambda r: (-r["score"], r["user_id"]))
    names = User.objects.in_bulk([r["user_id"] for r in board[:TOP]] + [request.user.id])
    for i, r in enumerate(board, start=1):
        r["position"] = i
    top = board[:TOP]
    for r in top:
        r["username"] = names[r["user_id"]].username
        r["is_me"] = r["user_id"] == request.user.id
    mine = next((r for r in board if r["user_id"] == request.user.id), None)
    return render(request, "leaderboard/leaderboard.html", {
        "rows": top, "mine": mine if mine and mine["position"] > TOP else None, "tab": tab, "total": len(board)})
