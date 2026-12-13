from django.shortcuts import render

from ai_engine.scenario_types import SCENARIO_TYPES, TYPE_SHORT
from .models import KnowledgeChunk
from .retriever import search

SECTIONS = [(v["id"], v["label"]) for v in SCENARIO_TYPES.values()] + [("all", "Habits that apply everywhere")]


def library(request):
    q = (request.GET.get("q") or "").strip()[:100]
    if q:
        hits = search(q, k=12)
        return render(request, "knowledge/library.html", {"q": q, "hits": hits, "sections": None})
    cards = list(KnowledgeChunk.objects.all())
    grouped = []
    for type_id, label in SECTIONS:
        items = [c for c in cards if (type_id in c.scenario_types and "all" not in c.scenario_types)
                 or (type_id == "all" and "all" in c.scenario_types)]
        grouped.append({"id": type_id, "label": label, "cards": items})
    return render(request, "knowledge/library.html", {"q": "", "hits": [], "sections": grouped,
                                                      "total": len(cards)})
