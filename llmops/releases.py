"""Prompt and config management: one immutable release = prompt + model + parameters."""
from __future__ import annotations
import hashlib, json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Release:
    name: str
    system_prompt: str
    routes: dict          # tier -> ordered list of [provider, model]
    max_tokens: int
    temperature: float
    fingerprint: str      # hash of the content; logged on every request

    def messages(self, question, context=""):
        user = f"<context>\n{context}\n</context>\n\n{question}" if context else question
        return [{"role": "system", "content": self.system_prompt}, {"role": "user", "content": user}]


def load_release(path) -> Release:
    raw = json.loads(Path(path).read_text())
    digest = hashlib.sha256(json.dumps(raw, sort_keys=True).encode()).hexdigest()[:12]
    return Release(raw["name"], raw["system_prompt"], raw["routes"], raw["max_tokens"],
                   raw["temperature"], digest)


def load_all(folder="releases") -> dict:
    found = [load_release(p) for p in sorted(Path(folder).glob("*.json"))]
    return {r.name: r for r in found}
