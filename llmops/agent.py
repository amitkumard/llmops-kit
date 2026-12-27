"""Agent operations: hard limits, a tool allowlist, approvals and loop detection."""
from __future__ import annotations
import json


class AgentStopped(Exception):
    pass


def run_agent(plan_next, tools, needs_approval=(), approve=lambda name, args: False,
              max_steps=8, max_usd=0.50, max_repeats=2, tracer=None):
    """`plan_next(history)` returns {"tool", "args", "usd"} or {"final", "usd"}."""
    history, spent, seen = [], 0.0, {}
    for _ in range(max_steps):
        step = plan_next(history)
        spent += step.get("usd", 0)
        if spent > max_usd:
            raise AgentStopped("budget")
        if "final" in step:
            return step["final"], history
        name, args = step["tool"], step["args"]
        if name not in tools:
            raise AgentStopped(f"tool not allowed: {name}")
        key = name + json.dumps(args, sort_keys=True)
        seen[key] = seen.get(key, 0) + 1
        if seen[key] > max_repeats:
            raise AgentStopped("loop detected")
        if name in needs_approval and not approve(name, args):
            history.append({"tool": name, "args": args, "result": "denied by reviewer"})
            continue
        if tracer:
            with tracer.span(f"execute_tool {name}", **{"gen_ai.operation.name": "execute_tool",
                                                         "gen_ai.tool.name": name}):
                result = tools[name](**args)
        else:
            result = tools[name](**args)
        history.append({"tool": name, "args": args, "result": result})
    raise AgentStopped("step limit")
