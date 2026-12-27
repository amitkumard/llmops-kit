"""Feature flag, canary and shadow release control."""
from __future__ import annotations
import hashlib
from dataclasses import dataclass


@dataclass
class Rollout:
    stable: str
    candidate: str | None = None
    canary_percent: float = 0.0
    shadow: bool = False
    enabled: bool = True          # kill switch for the whole feature

    def pick(self, user_id):
        """Sticky: a user stays in the same group while the percentage grows."""
        if not self.candidate:
            return self.stable
        h = int(hashlib.sha256(f"{self.candidate}:{user_id}".encode()).hexdigest(), 16) % 10_000
        return self.candidate if h < self.canary_percent * 100 else self.stable


def canary_decision(stable, canary, min_requests=200, max_error_gap=0.01,
                    max_latency_ratio=1.2, max_cost_ratio=1.25):
    """Compare two `metrics.summarise` results. Returns (decision, reasons)."""
    if canary["requests"] < min_requests:
        return "wait", [f"only {canary['requests']} of {min_requests} requests"]
    bad = []
    if canary["error_rate"] - stable["error_rate"] > max_error_gap:
        bad.append("error rate")
    if canary["p95_ms"] > stable["p95_ms"] * max_latency_ratio:
        bad.append("p95 latency")
    if (canary["cost_usd"] / canary["requests"]) > (stable["cost_usd"] / stable["requests"]) * max_cost_ratio:
        bad.append("cost per request")
    return ("rollback", bad) if bad else ("promote", [])
