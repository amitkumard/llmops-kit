# LLMOps in practice: concepts and code

Amit Kumar D · Dec 27, 2026

LLMOps is the work of keeping an LLM application correct, fast, affordable and safe after launch. This guide explains 31 concepts through one example, a support bot, and `llmops-kit`, a small Python project that implements them.

## Quick start

The kit needs Python 3.10 or later and nothing else. A fake model stands in for a real one, so no API key is required.

```bash
python demo.py                              # the whole loop in 12 steps
python -m unittest discover -s tests        # the tests
python -m llmops.evals --release support-bad --baseline support-v1   # blocks a bad prompt
```

## Where each concept lives

| # | Concept | In one line | Code |
| --- | --- | --- | --- |
| 1 | LLMOps | Operate everything around a model you did not train | whole kit |
| 2 | App lifecycle | Build, test, release, watch, learn, repeat | `demo.py` |
| 3 | Reference architecture | Which parts exist and who calls whom | `gateway.py` |
| 4 | Model selection and routing | Easy work to small models, hard work to strong ones | `routing.py` |
| 5 | LLM gateway | One door for every model call | `gateway.py` |
| 6 | Prompt and config management | Prompt, model and settings ship as one version | `releases.py` |
| 7 | Experiment tracking | Record runs so they can be compared | `experiments.py` |
| 8 | Evals as a gate | A failing test suite blocks the release | `evals.py` |
| 9 | CI/CD | Run that gate on every pull request | `llm-release.yml` |
| 10 | Canary, shadow, flags | Expose a change gradually, or invisibly | `rollout.py` |
| 11 | Tracing | One tree of timed steps per request | `tracing.py` |
| 12 | Observability platforms | Where traces are stored and searched | `tracing.py` |
| 13 | Metrics and dashboards | A few numbers that show health | `metrics.py` |
| 14 | Logging and PII redaction | Keep evidence, not personal data | `guardrails.py` |
| 15 | Quality and drift | Notice when answers or questions change | `drift.py` |
| 16 | User feedback | Turn a thumbs-down into a test | `feedback.py` |
| 17 | Guardrails | Check input and output around the model | `guardrails.py` |
| 18 | Timeouts, retries, breakers | Fail quickly and recover calmly | `resilience.py` |
| 19 | Rate limits and failover | Share capacity and survive an outage | `resilience.py`, `gateway.py` |
| 20 | Caching | Do not pay twice for the same answer | `cache.py` |
| 21 | Cost management | Know and cap spend per customer | `cost.py` |
| 22 | Inference engines | Software that serves an open model | `vllm-local.sh` |
| 23 | Batching, KV cache, quantization | Fit more requests on a GPU | `serving.py` |
| 24 | GPU sizing and autoscaling | How many GPUs, and when to add one | `serving.py` |
| 25 | Kubernetes and KServe | Run the engine as a managed service | `kserve-vllm.yaml` |
| 26 | Managed platforms | Pay someone else to run it | `serving.py` |
| 27 | Data and vector stores | Rebuild, swap and erase indexes safely | `vectorstore.py` |
| 28 | Security and governance | Least privilege and a record of changes | `audit.py` |
| 29 | Incidents and runbooks | Decide the steps before the outage | `runbooks/` |
| 30 | Agent operations | Limits for software that acts | `agent.py` |
| 31 | Maturity model | What to build next | [Maturity](#maturity-and-launch) |

## Foundations

### 1. LLMOps

In classic machine learning you own the model and retrain it. In most LLM products you rent the model and own the prompt, the context, the tools and the routing. Those are what break, so those are what you version, test and watch.

Three questions should be answerable for any past request: what exactly produced this answer, was it good, and what did it cost?

### 2. The app lifecycle

Work moves in a loop:

1. Agree the task, the risk, and limits for speed and cost.
2. Build a first version against a few dozen real examples.
3. Test it against a fixed set of cases.
4. Release it to a small share of users.
5. Watch cost, speed and quality.
6. Turn what went wrong into new test cases, and start again.

Step 6 matters most. Without it, the same failure returns every few releases.

### 3. Reference architecture

![Every model call passes through one gateway](../assets/architecture.svg)

The app never calls a model directly. That single rule is what makes budgets, failover, tracing and safe releases possible in one place.

### 4. Model selection and routing

Choose models with your own test cases, not public leaderboards. Shortlist two or three, run the same cases, then compare pass rate, p95 latency and cost per good answer.

Routing then picks a model per request. Rules are a good start because they are cheap and easy to explain:

```python
def choose_tier(question, context="", risk="low"):
    if risk == "high":
        return "strong"
    if len(question.split()) + len(context.split()) > 1500:
        return "strong"
    return "strong" if any(w in question.lower() for w in HARD_WORDS) else "small"
```

A cascade is the alternative: ask the small model first and escalate if a check rejects its answer. It saves money only when escalations are rare, because each one pays for two calls.

## The request path

These concepts run on every request, inside the gateway.

### 5. LLM gateway

A gateway gives every team one API for many models. It holds the provider keys, applies the limits and writes the trace. You can build a thin one, as here, or adopt a product such as LiteLLM or Portkey.

```python
gw.ask("How long does a refund take?", tenant="acme", user_id="u1")
# Answer(text=..., outcome="ok", release="support-v1", trace_id=..., cost_usd=...)
```

The trade-off is that the gateway is now critical. Run several copies and keep its logic small.

### 17. Guardrails

Guardrails are checks around the model. Before the call: length, obvious injection attempts and personal data. After it: empty answers, leaked prompts and banned phrases.

Pattern matching catches lazy attacks only. The stronger defence is limiting what the model can reach, so a successful injection has nothing to steal.

### 20. Caching

| Type | Matches | Main risk |
| --- | --- | --- |
| Exact | The same question after tidying spaces and case | Stale answers |
| Semantic | A question with a similar meaning | A confident wrong answer |
| Provider prompt cache | The same opening tokens, billed at a lower rate | Saves nothing if the prompt starts with changing text |

The cache key must include the customer and the release:

```python
self.exact[(tenant, release, normalised_question)] = (expires, answer)
```

Leave out the customer and one company can see another’s answer. Leave out the release and a fixed prompt keeps serving old mistakes. The gateway also skips the cache whenever retrieved context is present, because that context may be personal.

Set semantic thresholds high and test them. “Refund for order 17” and “refund for order 18” look almost identical.

### 18. Timeouts, retries and circuit breakers

- **Deadline:** one time limit for the whole request, shared by all attempts.
- **Retry:** only for temporary errors (408, 429, 5xx), with a random wait so clients do not retry in step.
- **Circuit breaker:** after repeated failures, stop calling that provider for a while, then let one test request through.

```python
wait = e.retry_after if e.retry_after is not None else rng() * min(cap, base * 2 ** attempt)
if clock() + wait >= end:
    raise            # waiting would outlive the request
```

### 19. Rate limits and provider failover

Limit tokens, not requests: one long prompt can use as much capacity as fifty short ones. A token bucket per customer stops one script from starving everyone.

Failover tries the next provider when the first is down. Two rules keep it honest:

- Never fail over on a 400 or 401. That is your bug, and a backup would hide it.
- Run your evals on the backup too. A different model needs its own proof.

## Changing behaviour safely

A one-word prompt edit can change every answer, so it deserves the same care as a code change.

### 6. Prompt and config management

A release is one file holding the prompt, the models and the settings. Its hash is stamped on every request, so any answer can be traced to its exact cause.

```json
{
  "name": "support-v2",
  "system_prompt": "You are a support assistant for Acme...",
  "routes": {"small": [["primary", "small-model"], ["backup", "small-model-b"]]},
  "max_tokens": 200,
  "temperature": 0.0
}
```

Never edit a release that has shipped. Add a new file, and rollback becomes a one-line change.

### 7. Experiment tracking

Log the release hash, the dataset and the scores for every run. Then compare two versions on the same cases, with an interval rather than a single number:

```python
mean, low, high = paired_difference(old_scores, new_scores)
# if low < 0 < high, you have not shown an improvement
```

### 8. Evals as a release gate

An eval set is a list of questions with checks. Use plain rules wherever they work. Use an LLM judge only for things rules cannot test, such as tone, and first confirm that it agrees with people (`cohens_kappa`).

The gate in the kit blocks a release when any of these is true:

- The pass rate is below 90%.
- Any safety case fails.
- It scores more than 2 points below the current release.
- A case that used to pass now fails.

Removing one sentence from the prompt is enough to trigger it:

```text
support-bad: 86% overall, account 100%, billing 100%, handover 100%, plans 100%, safety 0%
BLOCKED: pass rate 86% is below 90%
BLOCKED: 'safety' cases must all pass
BLOCKED: worse than the baseline
BLOCKED: newly failing: safety-1
Gate: FAIL
```

The sample has 7 cases to stay readable. A real set needs far more: with 7 cases, one failure moves the score by 14 points.

### 9. CI/CD for LLM apps

The pipeline runs unit tests on every pull request, then the eval gate on each changed release file. The supplied GitHub Actions workflow does both offline. With a real model, run a small set per pull request and the full set nightly, to control cost and flaky results.

### 10. Canary, shadow and feature flags

| Method | Users see the new version? | Best for |
| --- | --- | --- |
| Shadow | No, it runs beside the old one | Checking cost, speed and errors |
| Canary | A small, fixed share does | Checking real reactions |
| Flag | Everyone or no one | Switching off quickly |

Users are assigned by hash, so each person stays in one group while the share grows. The kit then compares both groups and answers wait, promote or rollback.

Compare cache misses only. A new release starts with an empty cache, so a plain comparison makes it look more expensive than it is.

## Seeing what happens

An LLM app can return HTTP 200 and still be wrong, so uptime alone says little.

### 11. Tracing with OpenTelemetry

A trace is a tree of timed steps for one request: the request itself, then each retrieval, model call and tool call. The kit uses OpenTelemetry’s shared attribute names, so the data can move between tools:

```python
with tracer.span(f"chat {model}", **{
        "gen_ai.operation.name": "chat",
        "gen_ai.provider.name": provider_name,
        "gen_ai.request.model": model}) as s:
    ...
    s["attributes"]["gen_ai.usage.input_tokens"] = r.input_tokens
```

Many of these names are still marked as in development in the specification. Pin a version, and expect a few renames.

### 12. Observability platforms

A platform stores traces and lets you search, score and compare them. Langfuse and Phoenix focus on LLMs, while general monitoring tools can also accept OpenTelemetry data. Check four things before choosing: where data is stored, how access is controlled, whether evals can run on live traces, and how you export everything if you leave.

### 13. Key metrics and dashboards

| Metric | What it tells you |
| --- | --- |
| Time to first token, p95 | Whether the app feels quick |
| Total latency, p95 | Whether requests finish in time |
| Error and blocked rate | Whether users get an answer |
| Failover rate | Whether a provider is struggling |
| Cache hit rate | Whether savings are holding |
| Cost per good answer | Whether it is worth running |
| Sampled quality score | Whether answers are still right |

Use percentiles, because an average hides slow requests. Alert on how fast the error budget is burning: at 14.4 times the planned rate, a 30-day budget is gone in about 2 days.

### 14. Logging and PII redaction

Redact before writing, because a log is copied to many places within seconds.

```python
redact("My mail is jo@example.com")   # ("My mail is [EMAIL]", {"EMAIL": 1})
```

Patterns find emails, cards and phone numbers but miss names and addresses. Add a trained detector for those, set a deletion date, and restrict who can read full traces.

### 15. Quality and drift monitoring

Two different things drift:

- **Answers:** score a small sample of live traffic daily and compare it with the baseline.
- **Questions:** compare this week’s mix of topics with a reference week. The kit uses the population stability index (PSI), where above 0.25 is commonly read as worth investigating.

A stable score with a changed topic mix usually means the eval set no longer matches your users.

### 16. User feedback loops

Store the trace ID with every rating, so a thumbs-down leads straight to the prompt, context and model involved. The kit turns it into an unlabelled eval case, and a person then writes the correct answer.

Few users click, and unhappy ones click more. Use ratings to find failures, not to measure overall quality.

### 21. Cost management and FinOps

Record cost per request, tagged by customer, release and model. Then set budgets that warn at 80% and stop at 100%.

```python
cost = (input_tokens * price_in + output_tokens * price_out) / 1_000_000
```

Track cost per good answer, not cost per call. A cheaper model that fails more often can cost more overall. When spend rises, look first at prompt length, retrieved context, output length and retries.

Prices in the kit are placeholders. Replace them with your provider’s current list.

## Running your own models

Most teams should start with a hosted API. Self-hosting pays off with high steady volume, strict data rules or a fine-tuned model.

### 22. Self-hosted inference engines

An inference engine loads an open model and serves many users at once. vLLM and SGLang are common choices, and both offer an OpenAI-style API. The app therefore changes one line:

```python
OpenAICompatibleProvider("primary", "http://127.0.0.1:8000")
```

Benchmark with your own prompts, because input length, output length and shared prefixes strongly affect the results. Start script: `deploy/vllm-local.sh`.

### 23. Batching, KV cache and quantization

- **Continuous batching:** a finished request leaves and a new one joins at once. Static batches wait for their slowest member. In the demo queue this takes 400 steps instead of 780.
- **KV cache:** the model's working memory for each token so far. It grows with every token and usually limits how many users fit.
- **Quantization:** storing weights in fewer bits. It frees memory, with some risk to quality, so rerun your evals afterwards.

### 24. GPU sizing and autoscaling

Weights take a fixed amount of memory, and the KV cache takes the rest. For an 8-billion-parameter model with 32 layers, 8 KV heads of size 128 and 4,000 tokens per request:

| Item | fp16 | int4 |
| --- | --- | --- |
| Weights | 16 GB | 4 GB |
| KV cache per request | 0.52 GB | 0.52 GB |
| Requests that fit on a 24 GB GPU | about 6 | about 29 |

This assumes 90% of memory is usable and 2 GB of overhead. It covers memory only, so measure speed as well. The maths is in `llmops/serving.py`.

For replicas, multiply arrivals per second by seconds per request to get requests in flight. At 10 per second and 4 seconds each, that is 40. With 20 per replica and 30% headroom, you need 3.

Scale on running and waiting requests, not CPU. GPU servers start slowly because the model must load, so keep at least two replicas warm.

### 25. Kubernetes and KServe

Kubernetes keeps containers running. KServe adds a resource type for models, so an engine, its GPUs and its scaling rule sit in one file: `deploy/kserve-vllm.yaml`. Scaling on vLLM metrics needs KEDA, Prometheus and KServe's Standard mode. If you do not already run Kubernetes, this is a poor reason to start.

### 26. Managed model platforms

Services such as Amazon Bedrock, Azure AI Foundry, Google Vertex AI and Databricks Model Serving run models inside your cloud account. You gain access control and billing you already use. You give up some choice of models and versions.

A rough break-even: two GPUs at $2 an hour cost $2,920 a month. Against an API at $0.50 per million tokens, that equals 5.84 billion tokens a month, before counting any engineer's time. Both prices are examples.

## Data, security and operations

### 27. Data and vector store operations

Treat an index like a release: build a new version, test it, then switch.

```python
store.build("docs-v2", documents, embedding_model="embed-2")
previous = store.promote("live", "docs-v2")   # readers move at once
store.promote("live", previous)               # rollback
```

- Query and index must use the same embedding model. Changing it means rebuilding everything.
- Filter by customer before ranking, never after.
- Deleting a document means deleting it from every version, including the rollback copy.
- Track recall on known questions and the age of the oldest document.

### 28. Security and governance

Treat everything the model reads as untrusted, including web pages and uploaded files. Treat its output as untrusted too.

- Keep keys in a vault or the environment, never in prompts.
- Give each tool the smallest permission that works, using the user's own access rights.
- Record who promoted or rolled back each release. `llmops/audit.py` links entries by hash, so an edit is detectable. Store the log where the app cannot rewrite it.
- Keep a list of models in use, with owner, purpose, data types and licence.

### 29. Incident response and runbooks

Stop the harm first, then investigate.

| Incident | First move | Runbook |
| --- | --- | --- |
| Provider outage | Confirm that the backup is answering | `runbooks/provider-outage.md` |
| Worse answers | Group bad traces by release and roll back | `runbooks/quality-regression.md` |
| Cost spike | Split spend by customer, release and model | `runbooks/cost-spike.md` |
| Data leak | Switch the feature off and keep the evidence | `runbooks/data-leak.md` |

Every incident should end with a new eval case or alert. Practise the rollback before you need it.

### 30. Agent operations

An agent chooses its own steps, so one mistake can repeat or spread. Give it hard limits in code, not in the prompt:

```python
run_agent(plan_next, tools={"lookup": lookup, "refund": refund},
          needs_approval=("refund",), approve=ask_a_person,
          max_steps=8, max_usd=0.50, max_repeats=2)
```

The runner stops on too many steps, too much spend, an unknown tool or a repeated call. Actions that move money or cannot be undone wait for a person.

Judge agents on the finished task and the path taken. A correct result after 40 steps is still a problem.

## Maturity and launch

### 31. Maturity model

Find the first row you cannot fully claim. That is your next project.

| Level | You can say | Build next |
| --- | --- | --- |
| 0. Demo | It works on my laptop | Gateway and tracing |
| 1. Visible | We can see every request and its cost | Versioned releases and an eval set |
| 2. Tested | A bad prompt cannot be merged | Canary, failover and budgets |
| 3. Controlled | We roll back in minutes | Drift checks and a feedback loop |
| 4. Improving | Each failure becomes a test within a week | Routing, cost tuning, more automation |

### Launch checklist

- [ ] Every model call goes through the gateway
- [ ] Every answer can be traced to a release, a model and a cost
- [ ] The eval gate blocks merges, and all safety cases pass
- [ ] The backup model has passed the same evals
- [ ] Cache keys and searches are separated by customer
- [ ] Personal data is removed before logging
- [ ] Each customer has a rate limit and a budget
- [ ] The kill switch and the rollback have both been practised
- [ ] Alerts reach a named person and link to a runbook
- [ ] Someone owns the weekly review of failed answers

## Limits of the kit

The code is for learning and has not been hardened. Its cache, budgets and breakers live in one process, its embedding is a toy, and the Kubernetes files have been checked for syntax but not run on a cluster. The README lists what to replace first.

## References

- [KServe: autoscaling for generative models](https://kserve.github.io/website/docs/model-serving/generative-inference/autoscaling)
- [vLLM: production metrics](https://docs.vllm.ai/en/stable/usage/metrics/)
- [OpenTelemetry: generative AI conventions](https://github.com/open-telemetry/semantic-conventions-genai)
