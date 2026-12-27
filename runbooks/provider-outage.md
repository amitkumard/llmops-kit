# Runbook: provider outage or rate limiting

**Trigger:** error-budget alert, or failover rate above 5%.

1. Check the traces: which provider, which status (429, 5xx or timeout)?
2. Confirm the breaker opened and the backup is answering.
3. If the backup is also struggling, set `Rollout.enabled = False` and show the fallback message.
4. If it is 429s, lower `tokens_per_minute` and pause batch jobs first.
5. Tell support what users see now.

**Recovered when:** error rate is normal for 30 minutes and traffic is back on the primary.
**Afterwards:** did the backup pass the same evals? If nobody knows, fix that first.
