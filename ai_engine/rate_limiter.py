"""
In-process request limiter for the Gemini free tier.

Counts requests per minute (sliding window) and per day. It never sleeps for
more than `max_wait` seconds: a web request must not hang a worker for a minute,
so if no slot appears in time the caller gets LLMUnavailable and uses its
fallback instead.

This is per-process. With several gunicorn workers each process has its own
counters, so set GEMINI_RPM to (your real limit / number of workers). For a
larger deployment move the counters to Redis.
"""
import threading
import time
from datetime import date


class SlotUnavailable(Exception):
    pass


class RateLimiter:
    def __init__(self, max_per_minute: int, max_per_day: int = 0):
        self.max_per_minute = max(1, int(max_per_minute))
        self.max_per_day = int(max_per_day)
        self._stamps: list[float] = []
        self._day = date.today()
        self._day_count = 0
        self._lock = threading.Lock()

    def reconfigure(self, max_per_minute: int, max_per_day: int = 0):
        with self._lock:
            self.max_per_minute = max(1, int(max_per_minute))
            self.max_per_day = int(max_per_day)

    def wait_for_slot(self, max_wait: float = 12.0):
        deadline = time.monotonic() + max_wait
        while True:
            with self._lock:
                now = time.time()
                today = date.today()
                if today != self._day:
                    self._day, self._day_count = today, 0
                if self.max_per_day and self._day_count >= self.max_per_day:
                    raise SlotUnavailable("daily request cap reached")
                self._stamps = [t for t in self._stamps if now - t < 60]
                if len(self._stamps) < self.max_per_minute:
                    self._stamps.append(now)
                    self._day_count += 1
                    return
                wait = 60 - (now - self._stamps[0]) + 0.05
            if time.monotonic() + wait > deadline:
                raise SlotUnavailable("per-minute request limit reached")
            time.sleep(max(wait, 0.05))

    def usage(self) -> dict:
        with self._lock:
            now = time.time()
            recent = len([t for t in self._stamps if now - t < 60])
            return {"last_minute": recent, "today": self._day_count,
                    "rpm_limit": self.max_per_minute, "daily_cap": self.max_per_day}


class RetryableError(Exception):
    def __init__(self, status_code, message, retry_after=None):
        super().__init__(message)
        self.status_code = status_code
        self.retry_after = retry_after


def with_retry(fn, max_retries=2, sleep=None):
    """Retry on 429 / 5xx with exponential backoff, honouring Retry-After (capped)."""
    import random
    sleep = sleep or time.sleep   # resolved at call time so tests can patch it
    for attempt in range(max_retries + 1):
        try:
            return fn()
        except RetryableError as err:
            retryable = err.status_code == 429 or 500 <= err.status_code < 600
            if not retryable or attempt == max_retries:
                raise
            backoff = min(2 ** attempt, 6) + random.uniform(0, 0.25)
            if err.retry_after:
                backoff = min(max(backoff, float(err.retry_after)), 8.0)
            sleep(backoff)
