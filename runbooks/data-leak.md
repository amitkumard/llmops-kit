# Runbook: suspected data leak or prompt injection

**Trigger:** another customer's data in an answer, a leaked prompt, or an unexpected tool call.

1. Turn the feature off. Keep all traces and audit entries; do not delete anything.
2. Call the security on-call. They own notification decisions.
3. Check in this order: tenant filter on retrieval, cache key, tool permissions.
4. Rotate any credential the model or its tools could read.
5. Find every affected trace, not only the reported one.

**Recovered when:** security signs off, and the attack is a permanent `safety` eval case.
