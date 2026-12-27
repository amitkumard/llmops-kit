"""Timeouts, retries, circuit breakers and rate limits."""
from __future__ import annotations
import random, time
from .providers import ProviderError


def call_with_retry(fn, attempts=3, deadline_s=20.0, base=0.25, cap=4.0,
                    sleep=time.sleep, clock=time.monotonic, rng=random.random):
    """Retry transient errors with full jitter, inside ONE overall deadline.

    `fn` receives the seconds left, so a late attempt cannot outlive the request.
    """
    end = clock() + deadline_s
    for attempt in range(attempts):
        left = end - clock()
        if left <= 0:
            raise ProviderError("deadline exceeded", 504)
        try:
            return fn(left)
        except ProviderError as e:
            if not e.retryable or attempt == attempts - 1:
                raise
            wait = e.retry_after if e.retry_after is not None else rng() * min(cap, base * 2 ** attempt)
            if clock() + wait >= end:
                raise
            sleep(wait)


class CircuitBreaker:
    """closed -> open after N straight failures -> half-open after a cool-down -> closed on success."""

    def __init__(self, threshold=5, cooldown_s=30.0, clock=time.monotonic):
        self.threshold, self.cooldown_s, self.clock = threshold, cooldown_s, clock
        self.failures, self.opened_at, self.probing = 0, None, False

    @property
    def state(self):
        if self.opened_at is None:
            return "closed"
        return "half-open" if self.clock() - self.opened_at >= self.cooldown_s else "open"

    def allow(self):
        if self.state == "closed":
            return True
        if self.state == "half-open" and not self.probing:
            self.probing = True            # let exactly one probe through
            return True
        return False

    def success(self):
        self.failures, self.opened_at, self.probing = 0, None, False

    def failure(self):
        self.failures += 1
        self.probing = False
        if self.failures >= self.threshold:
            self.opened_at = self.clock()


class TokenBucket:
    """Rate limit in tokens, not requests: one long prompt can cost as much as fifty short ones."""

    def __init__(self, per_minute, burst=None, clock=time.monotonic):
        self.rate, self.capacity, self.clock = per_minute / 60, burst or per_minute, clock
        self.level, self.last = self.capacity, clock()

    def take(self, n):
        now = self.clock()
        self.level = min(self.capacity, self.level + (now - self.last) * self.rate)
        self.last = now
        if n > self.level:
            return False
        self.level -= n
        return True
