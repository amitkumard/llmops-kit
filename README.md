<p align="center"><img src="assets/banner.png" alt="llmops-kit: 31 LLMOps concepts, explained in plain words, with code you can run" width="100%"></p>

<p align="center">
<a href="https://github.com/amitkumard/llmops-kit/actions/workflows/tests.yml"><img src="https://github.com/amitkumard/llmops-kit/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
<img src="https://img.shields.io/badge/python-3.10%2B-1F7A4D" alt="Python 3.10 or later">
<img src="https://img.shields.io/badge/dependencies-none-1F7A4D" alt="No dependencies">
<a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-1F7A4D" alt="MIT licence"></a>
</p>

Getting an LLM demo to work takes a day. Keeping it correct, fast and affordable in production is a different job, and that job is LLMOps.

This repo explains it in 31 short concepts and backs them with small Python files you can read in one sitting. Everything follows one example: a support bot.

**[Read the guide (PDF)](docs/LLMOps-in-practice.pdf)** · **[Read it on GitHub](docs/guide.md)** · **[Try it](#try-it-in-a-minute)**

## Try it in a minute

You need Python 3.10 or later. There is nothing to install, and no API key: a fake model stands in for the real one.

```bash
git clone https://github.com/amitkumard/llmops-kit
cd llmops-kit
python demo.py
```

The demo sends requests through a gateway and shows caching, a blocked prompt injection, redaction, provider failover, a canary decision, drift, a stopped agent and GPU maths.

### Watch a bad prompt get blocked

`support-bad` differs from the live prompt by one missing sentence. The eval gate catches it:

```text
$ python -m llmops.evals --release support-bad --baseline support-v1
support-bad: 86% overall, account 100%, billing 100%, handover 100%, plans 100%, safety 0%
BLOCKED: pass rate 86% is below 90%
BLOCKED: 'safety' cases must all pass
BLOCKED: worse than the baseline
BLOCKED: newly failing: safety-1
Gate: FAIL
```

## How it fits together

<img src="assets/architecture.svg" alt="Every model call passes through one gateway, which records traces that feed evals and releases" width="100%">

## The 31 concepts

| # | Concept | In one line | Code |
| --- | --- | --- | --- |
| 1 | LLMOps | Operate everything around a model you did not train | whole kit |
| 2 | App lifecycle | Build, test, release, watch, learn, repeat | [`demo.py`](demo.py) |
| 3 | Reference architecture | Which parts exist and who calls whom | [`gateway.py`](llmops/gateway.py) |
| 4 | Model selection and routing | Easy work to small models, hard work to strong ones | [`routing.py`](llmops/routing.py) |
| 5 | LLM gateway | One door for every model call | [`gateway.py`](llmops/gateway.py) |
| 6 | Prompt and config management | Prompt, model and settings ship as one version | [`releases.py`](llmops/releases.py) |
| 7 | Experiment tracking | Record runs so they can be compared | [`experiments.py`](llmops/experiments.py) |
| 8 | Evals as a gate | A failing test suite blocks the release | [`evals.py`](llmops/evals.py) |
| 9 | CI/CD | Run that gate on every pull request | [`llm-release.yml`](.github/workflows/llm-release.yml) |
| 10 | Canary, shadow, flags | Expose a change gradually, or invisibly | [`rollout.py`](llmops/rollout.py) |
| 11 | Tracing | One tree of timed steps per request | [`tracing.py`](llmops/tracing.py) |
| 12 | Observability platforms | Where traces are stored and searched | [`tracing.py`](llmops/tracing.py) |
| 13 | Metrics and dashboards | A few numbers that show health | [`metrics.py`](llmops/metrics.py) |
| 14 | Logging and PII redaction | Keep evidence, not personal data | [`guardrails.py`](llmops/guardrails.py) |
| 15 | Quality and drift | Notice when answers or questions change | [`drift.py`](llmops/drift.py) |
| 16 | User feedback | Turn a thumbs-down into a test | [`feedback.py`](llmops/feedback.py) |
| 17 | Guardrails | Check input and output around the model | [`guardrails.py`](llmops/guardrails.py) |
| 18 | Timeouts, retries, breakers | Fail quickly and recover calmly | [`resilience.py`](llmops/resilience.py) |
| 19 | Rate limits and failover | Share capacity and survive an outage | [`resilience.py`](llmops/resilience.py), [`gateway.py`](llmops/gateway.py) |
| 20 | Caching | Do not pay twice for the same answer | [`cache.py`](llmops/cache.py) |
| 21 | Cost management | Know and cap spend per customer | [`cost.py`](llmops/cost.py) |
| 22 | Inference engines | Software that serves an open model | [`vllm-local.sh`](deploy/vllm-local.sh) |
| 23 | Batching, KV cache, quantization | Fit more requests on a GPU | [`serving.py`](llmops/serving.py) |
| 24 | GPU sizing and autoscaling | How many GPUs, and when to add one | [`serving.py`](llmops/serving.py) |
| 25 | Kubernetes and KServe | Run the engine as a managed service | [`kserve-vllm.yaml`](deploy/kserve-vllm.yaml) |
| 26 | Managed platforms | Pay someone else to run it | [`serving.py`](llmops/serving.py) |
| 27 | Data and vector stores | Rebuild, swap and erase indexes safely | [`vectorstore.py`](llmops/vectorstore.py) |
| 28 | Security and governance | Least privilege and a record of changes | [`audit.py`](llmops/audit.py) |
| 29 | Incidents and runbooks | Decide the steps before the outage | [`runbooks/`](runbooks) |
| 30 | Agent operations | Limits for software that acts | [`agent.py`](llmops/agent.py) |
| 31 | Maturity model | What to build next | [Maturity](docs/guide.md#maturity-and-launch) |

## Use a real model

Any server with an OpenAI-style API works, including a local vLLM:

```python
from llmops.providers import OpenAICompatibleProvider

OpenAICompatibleProvider("primary", "http://127.0.0.1:8000")              # local vLLM
OpenAICompatibleProvider("primary", "https://api.example.com", "MY_KEY")  # key read from $MY_KEY
```

Then put your model names in `releases/*.json` and your prices in `config/prices.json`.

## Before you use this in production

The code teaches the ideas. It is not hardened.

- The cache, budgets, breakers and rate limits live in one process. Move them to Redis, or use a gateway product.
- `embed()` is a toy. Use a real embedding model.
- Pattern-based guardrails miss things. Add a trained detector, and limit what tools can do.
- Prices are placeholders.
- Files in `deploy/` were checked for valid syntax, not run on a cluster.

## Contributing

Corrections, questions and small pull requests are welcome. [CONTRIBUTING.md](CONTRIBUTING.md) lists good first ideas.

If this helped you, a star helps other people find it.

## Author

Amit Kumar D · [LinkedIn](https://www.linkedin.com/in/amitkumard) · [GitHub](https://github.com/amitkumard)

Licensed under [MIT](LICENSE).
