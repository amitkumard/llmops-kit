"""The gateway: the one door every model call goes through."""
from __future__ import annotations
from dataclasses import dataclass
from . import guardrails
from .providers import ProviderError
from .resilience import CircuitBreaker, TokenBucket, call_with_retry
from .routing import choose_tier

FALLBACK = "Sorry, I can't answer that right now. A person will follow up."


@dataclass
class Answer:
    text: str
    outcome: str            # ok | blocked | error
    release: str
    trace_id: str
    reason: str | None = None
    cost_usd: float = 0.0


class Gateway:
    def __init__(self, providers, releases, rollout, cache, meter, tracer,
                 tokens_per_minute=60_000, retry=None, breaker=None):
        self.providers, self.releases, self.rollout = providers, releases, rollout
        self.cache, self.meter, self.tracer = cache, meter, tracer
        self.tpm, self.retry = tokens_per_minute, retry or {}
        self.buckets = {}
        self.breakers = {n: CircuitBreaker(**(breaker or {})) for n in providers}

    def ask(self, question, tenant, user_id, context="", risk="low"):
        name = self.rollout.pick(user_id)
        answer = self._run(self.releases[name], question, tenant, context, risk)
        if self.rollout.shadow and self.rollout.candidate and name == self.rollout.stable:
            # Users never see this. Run it on a queue in production so it adds no latency.
            self._run(self.releases[self.rollout.candidate], question, tenant, context, risk, shadow=True)
        return answer

    def _run(self, rel, question, tenant, context, risk, shadow=False):
        with self.tracer.span("shadow" if shadow else "request", **{
                "app.tenant": tenant, "app.release": rel.name, "app.release_hash": rel.fingerprint}) as span:
            attrs = span["attributes"]

            def done(text, outcome, reason=None, usd=0.0):
                attrs.update({"app.outcome": outcome, "app.cost_usd": usd})
                if reason:
                    attrs["app.reason"] = reason
                return Answer(text, outcome, rel.name, span["trace_id"], reason, usd)

            if not self.rollout.enabled:
                return done(FALLBACK, "blocked", "kill_switch")
            if (problem := guardrails.check_input(question)):
                return done(FALLBACK, "blocked", problem)
            if self.meter.status(tenant) == "block":
                return done(FALLBACK, "blocked", "budget")
            safe, counts = guardrails.redact(question)
            attrs["app.question"], attrs["app.pii_redacted"] = safe, sum(counts.values())

            # Only context-free answers are cached: retrieved context can be user-specific.
            if not context:
                hit, kind = self.cache.get(tenant, rel.fingerprint, safe)
                attrs["app.cache"] = kind
                if hit:
                    return done(hit, "ok")

            estimate = int((len(rel.system_prompt + safe + context) / 4) + rel.max_tokens)
            bucket = self.buckets.setdefault(tenant, TokenBucket(self.tpm))
            if not bucket.take(estimate):
                return done(FALLBACK, "blocked", "rate_limit")

            tier = choose_tier(safe, context, risk)
            attrs["app.tier"] = tier
            try:
                result = self._call_first_healthy(rel, rel.routes[tier], safe, context, attrs)
            except ProviderError as e:
                return done(FALLBACK, "error", str(e))

            usd = self.meter.cost(result.model, result.input_tokens, result.output_tokens)
            self.meter.add("_shadow" if shadow else tenant, usd)   # never bill a customer for a shadow run
            if (problem := guardrails.check_output(result.text, rel.system_prompt)):
                return done(FALLBACK, "blocked", problem, usd)
            if not context:
                self.cache.put(tenant, rel.fingerprint, safe, result.text)
            return done(result.text, "ok", usd=usd)

    def _call_first_healthy(self, rel, targets, question, context, attrs):
        last = ProviderError("no healthy provider", 503)
        for i, (provider_name, model) in enumerate(targets):
            breaker = self.breakers[provider_name]
            if not breaker.allow():
                continue
            attrs["app.failover"] = i > 0

            def once(seconds_left):
                with self.tracer.span(f"chat {model}", **{
                        "gen_ai.operation.name": "chat", "gen_ai.provider.name": provider_name,
                        "gen_ai.request.model": model}) as s:
                    r = self.providers[provider_name].complete(
                        model, rel.messages(question, context), rel.max_tokens, rel.temperature, seconds_left)
                    s["attributes"].update({"gen_ai.response.model": r.model,
                                            "gen_ai.usage.input_tokens": r.input_tokens,
                                            "gen_ai.usage.output_tokens": r.output_tokens})
                    r.model = model          # price by the name we asked for
                    return r
            try:
                result = call_with_retry(once, **self.retry)
                breaker.success()
                return result
            except ProviderError as e:
                last = e
                if e.status in (400, 401, 403, 404, 422):
                    breaker.probing = False   # our bug, not an outage: do not hide it by failing over
                    raise
                breaker.failure()
        raise last
