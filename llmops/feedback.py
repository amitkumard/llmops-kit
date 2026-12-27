"""Feedback loop: link a thumbs-down to its trace, then turn it into an eval candidate."""
from __future__ import annotations


class FeedbackStore:
    def __init__(self):
        self.items = []

    def add(self, trace_id, rating, comment=""):
        if rating not in ("up", "down"):
            raise ValueError("rating must be 'up' or 'down'")
        self.items.append({"trace_id": trace_id, "rating": rating, "comment": comment})

    def eval_candidates(self, spans):
        """Unlabelled on purpose: a person writes the expected answer before it joins the golden set."""
        roots = {s["trace_id"]: s for s in spans if s["name"] == "request"}
        return [{"id": f"fb-{i['trace_id'][:8]}", "tag": "from_feedback",
                 "question": roots[i["trace_id"]]["attributes"].get("app.question", ""),
                 "comment": i["comment"], "needs_label": True}
                for i in self.items if i["rating"] == "down" and i["trace_id"] in roots]
