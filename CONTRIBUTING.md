# Contributing

Small, focused pull requests are welcome.

- Keep the core free of third-party packages, so anyone can run it in a minute.
- Add a test for any behaviour you change, and run `python -m unittest discover -s tests`.
- Explain the idea in plain words in `docs/guide.md` if you add a concept.

Good first contributions: a real embedding model behind `embed()`, a Redis cache, an OpenTelemetry exporter, or results from running `deploy/kserve-vllm.yaml` on a real cluster.
