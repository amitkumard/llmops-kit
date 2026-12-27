"""Append-only audit log. Each entry hashes the one before it, so edits are detectable."""
import hashlib, json, time


class AuditLog:
    def __init__(self):
        self.entries = []

    @staticmethod
    def _hash(body):
        return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()

    def add(self, actor, action, target):
        body = {"at": time.time(), "actor": actor, "action": action, "target": target,
                "prev": self.entries[-1]["hash"] if self.entries else ""}
        self.entries.append({**body, "hash": self._hash(body)})

    def verify(self):
        prev = ""
        for e in self.entries:
            body = {k: v for k, v in e.items() if k != "hash"}
            if e["prev"] != prev or self._hash(body) != e["hash"]:
                return False
            prev = e["hash"]
        return True
