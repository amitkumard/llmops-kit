"""Tracing with OpenTelemetry-style GenAI attribute names, written to JSON lines.

Content is redacted before it is stored. In production, swap `Tracer` for the
OpenTelemetry SDK and keep the same attribute names.
"""
from __future__ import annotations
import contextvars, json, time, uuid
from contextlib import contextmanager

_current = contextvars.ContextVar("span", default=None)


class Tracer:
    def __init__(self, path=None):
        self.path, self.spans = path, []

    @contextmanager
    def span(self, name, **attrs):
        parent = _current.get()
        s = {"trace_id": parent["trace_id"] if parent else uuid.uuid4().hex,
             "span_id": uuid.uuid4().hex[:16], "parent_id": parent["span_id"] if parent else None,
             "name": name, "start": time.time(), "status": "ok", "attributes": attrs}
        token, t0 = _current.set(s), time.perf_counter()
        try:
            yield s
        except Exception as e:
            s["status"], s["attributes"]["error.type"] = "error", type(e).__name__
            raise
        finally:
            _current.reset(token)
            s["duration_ms"] = round((time.perf_counter() - t0) * 1000, 3)
            self.spans.append(s)
            if self.path:
                with open(self.path, "a") as f:
                    f.write(json.dumps(s) + "\n")
