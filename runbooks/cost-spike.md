# Runbook: cost spike

**Trigger:** hourly spend is twice the same hour yesterday.

1. Split spend by tenant, release and model.
2. One tenant: check for a script or a loop, then apply a budget.
3. One release: compare input tokens per request. Longer prompts and extra context are the usual cause.
4. Falling cache hit rate: did a release change its fingerprint and empty the cache?
5. Agents: check steps per task and repeated tool calls.

**Recovered when:** cost per good answer is back in its normal range.
