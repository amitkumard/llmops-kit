"""Token cost, spend per tenant, and budgets."""
from __future__ import annotations
import json
from collections import defaultdict
from pathlib import Path


class CostMeter:
    def __init__(self, prices, budgets=None):
        self.prices, self.budgets = prices, budgets or {}
        self.spend = defaultdict(float)

    @classmethod
    def from_file(cls, path="config/prices.json", budgets=None):
        return cls(json.loads(Path(path).read_text())["usd_per_million_tokens"], budgets)

    def cost(self, model, input_tokens, output_tokens):
        p = self.prices[model]              # KeyError on purpose: an unpriced model is a bug
        return (input_tokens * p["input"] + output_tokens * p["output"]) / 1_000_000

    def add(self, tenant, usd):
        self.spend[tenant] += usd

    def status(self, tenant):
        """ok below 80% of budget, then warn, then block."""
        limit = self.budgets.get(tenant)
        if not limit:
            return "ok"
        used = self.spend[tenant] / limit
        return "block" if used >= 1 else "warn" if used >= 0.8 else "ok"
