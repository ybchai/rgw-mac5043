"""Policy Authority (TB1): versioned subjects, attributes and policies, plus the revocation log.
Its live state is also the oracle: the correct decision at this instant."""
import copy, sqlite3
from pathlib import Path

def permits(rule, attrs):
    """ABAC rule: active subject AND enough clearance AND (same department OR allowed cross-department role)."""
    return bool(attrs["active"] and attrs["clearance"] >= rule["clearance"] and (attrs["department"] == rule["department"] or attrs["role"] in rule["roles"]))

class Authority:
    def __init__(self, subjects, policies, path: Path | None = None):
        self.subjects, self.policies = copy.deepcopy(subjects), copy.deepcopy(policies)
        self.db = sqlite3.connect(path or ":memory:")
        self.db.execute("CREATE TABLE IF NOT EXISTS revocation_event(event_id INTEGER PRIMARY KEY, kind TEXT, target TEXT, committed_at REAL, new_version INT)")
    def decide(self, pid, policy): return permits(self.policies[policy], self.subjects[pid])
    def snapshot(self): return copy.deepcopy(self.subjects), copy.deepcopy(self.policies)
    def revoke(self, kind, target, change, now):
        item = (self.policies if kind == "policy" else self.subjects)[target]; item.update(change); item["version"] += 1
        self.db.execute("INSERT INTO revocation_event(kind,target,committed_at,new_version) VALUES(?,?,?,?)", (kind, target, now, item["version"]))
