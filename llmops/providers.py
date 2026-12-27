"""Model providers behind one interface, so the rest of the code never sees a vendor SDK."""
from __future__ import annotations
import json, os, time, urllib.error, urllib.request
from dataclasses import dataclass


class ProviderError(Exception):
    def __init__(self, message, status=None, retryable=False, retry_after=None):
        super().__init__(message)
        self.status, self.retryable, self.retry_after = status, retryable, retry_after


@dataclass
class Completion:
    text: str
    input_tokens: int
    output_tokens: int
    model: str
    provider: str


class MockProvider:
    """Deterministic stand-in. `fail_times` raises that many 503s before succeeding."""

    def __init__(self, name="mock", answers=None, fail_times=0, status=503, latency=0.0):
        self.name, self.answers = name, answers or {}
        self.fail_times, self.status, self.latency = fail_times, status, latency
        self.calls = 0

    def complete(self, model, messages, max_tokens=256, temperature=0.0, timeout=30.0):
        self.calls += 1
        if self.latency:
            time.sleep(self.latency)
        if self.fail_times > 0:
            self.fail_times -= 1
            raise ProviderError(f"{self.name} returned {self.status}", self.status,
                                retryable=self.status in (408, 429, 500, 502, 503, 504))
        question = messages[-1]["content"].lower()
        text = next((a for k, a in self.answers.items() if k in question),
                    "I don't know. Let me connect you to a person.")
        words = sum(len(m["content"].split()) for m in messages)
        return Completion(text, int(words * 1.3), int(len(text.split()) * 1.3), model, self.name)


class OpenAICompatibleProvider:
    """Works with any server that speaks /v1/chat/completions, including a local vLLM."""

    def __init__(self, name, base_url, api_key_env=None):
        self.name, self.base_url, self.api_key_env = name, base_url.rstrip("/"), api_key_env

    def complete(self, model, messages, max_tokens=256, temperature=0.0, timeout=30.0):
        headers = {"Content-Type": "application/json"}
        if self.api_key_env:                       # the key stays in the environment
            headers["Authorization"] = "Bearer " + os.environ[self.api_key_env]
        body = json.dumps({"model": model, "messages": messages, "max_tokens": max_tokens,
                           "temperature": temperature}).encode()
        req = urllib.request.Request(self.base_url + "/v1/chat/completions", body, headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = json.load(r)
        except urllib.error.HTTPError as e:
            after = e.headers.get("Retry-After")
            raise ProviderError(f"HTTP {e.code}", e.code, e.code in (408, 429, 500, 502, 503, 504),
                                float(after) if after and after.isdigit() else None) from e
        except (urllib.error.URLError, TimeoutError) as e:
            raise ProviderError(str(e), None, retryable=True) from e
        usage = data.get("usage", {})
        return Completion(data["choices"][0]["message"]["content"] or "",
                          usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0),
                          data.get("model", model), self.name)
