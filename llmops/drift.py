"""Quality and drift monitoring."""
from __future__ import annotations
import math


def psi(expected, actual):
    """Population stability index over category counts (topics, languages, length buckets).
    Common reading: under 0.1 stable, 0.1 to 0.25 look closer, above 0.25 investigate."""
    keys, e_n, a_n = set(expected) | set(actual), sum(expected.values()), sum(actual.values())
    total = 0.0
    for k in keys:
        e = max(expected.get(k, 0) / e_n, 1e-4)
        a = max(actual.get(k, 0) / a_n, 1e-4)
        total += (a - e) * math.log(a / e)
    return total


def quality_alert(scores, baseline, window=50, drop=0.05):
    """True when the rolling mean of sampled judge scores falls well below the baseline."""
    if len(scores) < window:
        return False
    return baseline - sum(scores[-window:]) / window > drop
