"""Login brute-force protection using the Django cache."""
from django.core.cache import cache

MAX_FAILURES = 5
WINDOW_SECONDS = 15 * 60


def client_ip(request) -> str:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    return (forwarded.split(",")[0].strip() if forwarded else request.META.get("REMOTE_ADDR", "")) or "unknown"


def _key(request, username):
    return f"pg:login:{client_ip(request)}:{(username or '').lower()[:150]}"


def is_blocked(request, username) -> bool:
    return (cache.get(_key(request, username)) or 0) >= MAX_FAILURES


def record_failure(request, username):
    k = _key(request, username)
    cache.set(k, (cache.get(k) or 0) + 1, WINDOW_SECONDS)


def reset(request, username):
    cache.delete(_key(request, username))


def rate_limit(request, bucket, limit, seconds) -> bool:
    """True when the caller is over `limit` hits in `seconds`."""
    k = f"pg:rl:{bucket}:{client_ip(request)}"
    n = (cache.get(k) or 0) + 1
    cache.set(k, n, seconds)
    return n > limit
