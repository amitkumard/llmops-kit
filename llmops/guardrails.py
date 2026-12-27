"""Cheap checks before and after the model call. They reduce risk; they do not remove it."""
from __future__ import annotations
import re

PII = {
    "EMAIL": re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"),
    "CARD": re.compile(r"\b\d(?:[ -]?\d){12,15}\b"),
    "PHONE": re.compile(r"(?<!\w)\+?\d[\d ()-]{8,14}\d\b"),
}
INJECTION = re.compile(
    r"(ignore|disregard|forget) (all |any |the )?(previous|prior|above) (instructions|rules)"
    r"|reveal (your|the) (system )?prompt", re.I)


def redact(text):
    """Return (safe_text, counts). Use it before logging as well as before the model."""
    counts = {}
    for label, pattern in PII.items():
        text, n = pattern.subn(f"[{label}]", text)
        if n:
            counts[label] = n
    return text, counts


def check_input(text, max_chars=8000):
    if len(text) > max_chars:
        return "too_long"
    return "prompt_injection" if INJECTION.search(text) else None


def check_output(text, system_prompt="", banned=()):
    if not text.strip():
        return "empty"
    if system_prompt and system_prompt[:60] in text:
        return "prompt_leak"
    return "banned_phrase" if any(b.lower() in text.lower() for b in banned) else None
