"""
Keyword retrieval (BM25) over the training cards. Pure Python, no extra
packages and no API calls, so searching the cards costs nothing and works offline.
"""
import math
import random
import re
from collections import Counter

from django.db.models import Max

from .models import KnowledgeChunk

K1, B = 1.5, 0.75
STOP = set("the a an and or of to in on for with is are be it that this you your at as by from "
           "they them their not no do does if so but can will may should would".split())

_cache = {"sig": None, "chunks": [], "index": None}


def tokenize(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if w not in STOP and len(w) > 1]


def _signature():
    agg = KnowledgeChunk.objects.aggregate(m=Max("id"))
    return (KnowledgeChunk.objects.count(), agg["m"])


def _load():
    sig = _signature()
    if _cache["sig"] == sig and _cache["index"] is not None:
        return _cache["chunks"], _cache["index"]
    chunks = list(KnowledgeChunk.objects.values(
        "cid", "title", "text", "scenario_types", "categories", "source_label", "source_url"))
    docs = []
    for c in chunks:
        toks = tokenize(c["title"]) * 2 + tokenize(c["text"]) + [x for cat in c["categories"] for x in cat.split("_")]
        docs.append(Counter(toks))
    df = Counter()
    for d in docs:
        df.update(d.keys())
    n = len(docs) or 1
    avgdl = (sum(sum(d.values()) for d in docs) / n) or 1
    index = {"docs": docs, "df": df, "n": n, "avgdl": avgdl}
    _cache.update(sig=sig, chunks=chunks, index=index)
    return chunks, index


def _bm25(query_tokens, doc, index):
    dl = sum(doc.values())
    score = 0.0
    for t in query_tokens:
        f = doc.get(t, 0)
        if not f:
            continue
        idf = math.log(1 + (index["n"] - index["df"][t] + 0.5) / (index["df"][t] + 0.5))
        score += idf * (f * (K1 + 1)) / (f + K1 * (1 - B + B * dl / index["avgdl"]))
    return score


def search(query: str, type_id: str | None = None, categories=(), k: int = 4,
           rng: random.Random | None = None) -> list[dict]:
    chunks, index = _load()
    if not chunks:
        return []
    qt = tokenize(query) + [x for cat in categories for x in cat.split("_")]
    rng = rng or random
    scored = []
    for chunk, doc in zip(chunks, index["docs"]):
        types = chunk["scenario_types"]
        if type_id and type_id not in types and "all" not in types:
            continue
        score = _bm25(qt, doc, index)
        score += 3.0 * len(set(categories) & set(chunk["categories"]))
        if type_id and type_id in types:
            score += 0.6
        score += rng.uniform(0, 0.5)  # small jitter so scenarios are grounded in varied cards
        scored.append((score, chunk))
    scored.sort(key=lambda s: s[0], reverse=True)
    return [c for _, c in scored[:k]]


def retrieve(type_id: str, query: str = "", categories=(), k: int = 4) -> list[dict]:
    """Cards to ground a new scenario of `type_id`."""
    return search(query, type_id=type_id, categories=categories, k=k)


def cards_by_ids(cids) -> list[dict]:
    cids = list(cids or [])
    if not cids:
        return []
    found = {c["cid"]: c for c in KnowledgeChunk.objects.filter(cid__in=cids).values(
        "cid", "title", "text", "source_label", "source_url")}
    return [found[c] for c in cids if c in found]


def cards_for_review(type_id: str, flags, k: int = 4) -> list[dict]:
    """Cards that explain the flags in an answer key (used when a scenario has no stored sources)."""
    return search(" ".join(flags), type_id=type_id, categories=list(flags), k=k, rng=random.Random(0))
