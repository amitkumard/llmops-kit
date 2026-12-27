"""Experiment tracking: log every run, then compare two runs on the same cases."""
from __future__ import annotations
import json, random, time


def log_run(path, release, dataset, result, **notes):
    row = {"at": time.time(), "release": release.name, "release_hash": release.fingerprint,
           "dataset": dataset, "pass_rate": result["pass_rate"], "by_tag": result["by_tag"], **notes}
    with open(path, "a") as f:
        f.write(json.dumps(row) + "\n")
    return row


def paired_difference(a, b, rounds=2000, seed=0):
    """Mean of b-a with a 95% bootstrap interval. If the interval spans 0, you have not shown a win."""
    d, rng = [float(y) - float(x) for x, y in zip(a, b)], random.Random(seed)
    means = sorted(sum(rng.choices(d, k=len(d))) / len(d) for _ in range(rounds))
    return sum(d) / len(d), means[int(rounds * 0.025)], means[int(rounds * 0.975)]
