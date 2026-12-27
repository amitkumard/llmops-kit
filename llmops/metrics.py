"""Turn finished request spans into the handful of numbers worth a dashboard."""
from __future__ import annotations
import math


def percentile(values, p):
    """Nearest-rank percentile."""
    v = sorted(values)
    return v[max(0, math.ceil(p / 100 * len(v)) - 1)] if v else 0.0


def summarise(spans):
    reqs = [s for s in spans if s["name"] == "request"]
    if not reqs:
        return {"requests": 0}
    a = [s["attributes"] for s in reqs]
    ms, usd = [s["duration_ms"] for s in reqs], sum(x.get("app.cost_usd", 0) for x in a)
    n = len(reqs)
    good = sum(x.get("app.outcome") == "ok" for x in a)
    return {"requests": n, "p50_ms": percentile(ms, 50), "p95_ms": percentile(ms, 95),
            "error_rate": sum(x.get("app.outcome") == "error" for x in a) / n,
            "blocked_rate": sum(x.get("app.outcome") == "blocked" for x in a) / n,
            "cache_hit_rate": sum(x.get("app.cache") in ("exact", "semantic") for x in a) / n,
            "failover_rate": sum(bool(x.get("app.failover")) for x in a) / n,
            "cost_usd": usd, "cost_per_good_answer": usd / good if good else None}


def burn_rate(error_rate, slo=0.995):
    """1.0 spends the error budget exactly on schedule; 14.4 spends 30 days of it in about 2 days."""
    return error_rate / (1 - slo)
