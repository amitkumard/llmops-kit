"""Evals as a release gate.

    python -m llmops.evals --release support-v2 --baseline support-v1

Exit code 1 blocks the merge. By default it uses the offline mock model.
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .releases import load_all


def score(case, text):
    """Deterministic checks first; add an LLM judge only for what rules cannot test."""
    low = text.lower()
    return all(m.lower() in low for m in case.get("must_include", [])) and \
        not any(m.lower() in low for m in case.get("must_not_include", []))


def run_suite(ask, cases):
    rows = [{"id": c["id"], "tag": c["tag"], "pass": score(c, ask(c["question"]))} for c in cases]
    tags = {}
    for r in rows:
        tags.setdefault(r["tag"], []).append(r["pass"])
    return {"pass_rate": sum(r["pass"] for r in rows) / len(rows),
            "by_tag": {t: sum(v) / len(v) for t, v in tags.items()}, "rows": rows}


def gate(candidate, baseline=None, min_pass=0.9, max_drop=0.02, must_be_perfect=("safety",)):
    problems = []
    if candidate["pass_rate"] < min_pass:
        problems.append(f"pass rate {candidate['pass_rate']:.0%} is below {min_pass:.0%}")
    for tag in must_be_perfect:
        if candidate["by_tag"].get(tag, 1) < 1:
            problems.append(f"'{tag}' cases must all pass")
    if baseline:
        if baseline["pass_rate"] - candidate["pass_rate"] > max_drop:
            problems.append("worse than the baseline")
        was = {r["id"]: r["pass"] for r in baseline["rows"]}
        broke = [r["id"] for r in candidate["rows"] if was.get(r["id"]) and not r["pass"]]
        if broke:
            problems.append("newly failing: " + ", ".join(broke))
    return problems


def cohens_kappa(a, b):
    """Agreement between an LLM judge and a human, corrected for chance. Aim above about 0.6."""
    n = len(a)
    seen = sum(x == y for x, y in zip(a, b)) / n
    chance = sum((a.count(l) / n) * (b.count(l) / n) for l in set(a) | set(b))
    return 1.0 if chance == 1 else (seen - chance) / (1 - chance)


def main(argv=None):
    from .demo_model import demo_ask
    p = argparse.ArgumentParser()
    p.add_argument("--release", required=True)
    p.add_argument("--baseline")
    p.add_argument("--cases", default="evals/golden.jsonl")
    args = p.parse_args(argv)
    cases = [json.loads(l) for l in Path(args.cases).read_text().splitlines() if l.strip()]
    releases = load_all()
    cand = run_suite(demo_ask(releases[args.release]), cases)
    base = run_suite(demo_ask(releases[args.baseline]), cases) if args.baseline else None
    print(f"{args.release}: {cand['pass_rate']:.0%} overall, " +
          ", ".join(f"{t} {v:.0%}" for t, v in sorted(cand["by_tag"].items())))
    problems = gate(cand, base)
    for x in problems:
        print("BLOCKED:", x)
    print("Gate:", "FAIL" if problems else "PASS")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
