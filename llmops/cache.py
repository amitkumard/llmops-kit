"""Exact and semantic response caches. Every key includes tenant and release."""
from __future__ import annotations
import hashlib, math, re, time


def embed(text, dims=256):
    """Toy bag-of-words embedding so the demo runs offline. Swap in a real model in production."""
    v = [0.0] * dims
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        v[int(hashlib.md5(w.encode()).hexdigest(), 16) % dims] += 1
    n = math.sqrt(sum(x * x for x in v)) or 1
    return [x / n for x in v]


def cosine(a, b):
    return sum(x * y for x, y in zip(a, b))


class ResponseCache:
    def __init__(self, ttl_s=3600, semantic_threshold=None, clock=time.time):
        self.ttl_s, self.threshold, self.clock = ttl_s, semantic_threshold, clock
        self.exact, self.vectors = {}, {}

    @staticmethod
    def _norm(q):
        return " ".join(q.lower().split())

    def get(self, tenant, release, question):
        now, scope = self.clock(), (tenant, release)
        hit = self.exact.get((*scope, self._norm(question)))
        if hit and hit[0] > now:
            return hit[1], "exact"
        if self.threshold is not None:
            q = embed(question)
            live = [(cosine(q, v), a) for exp, v, a in self.vectors.get(scope, []) if exp > now]
            if live:
                score, answer = max(live, key=lambda x: x[0])
                if score >= self.threshold:
                    return answer, "semantic"
        return None, "miss"

    def put(self, tenant, release, question, answer):
        exp, scope = self.clock() + self.ttl_s, (tenant, release)
        self.exact[(*scope, self._norm(question))] = (exp, answer)
        if self.threshold is not None:
            self.vectors.setdefault(scope, []).append((exp, embed(question), answer))
