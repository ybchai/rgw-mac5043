"""Retrieval gateway (TB2). One search/retrieve path; a model only changes how authorisation state is obtained."""
import sqlite3
from pathlib import Path
from . import authority, keys, pets

class Gateway:
    def __init__(self, pa, store, ks, clock, log: Path | None = None):
        self.pa, self.store, self.ks, self.clock = pa, store, ks, clock
        self.index_key = ks.secret("index"); self.log = sqlite3.connect(log or ":memory:")
        self.log.execute("CREATE TABLE IF NOT EXISTS audit_log(subject_pid TEXT, doc_id TEXT, decision TEXT, reason TEXT, ts REAL)")
    def decide(self, pid, policy): raise NotImplementedError
    def search(self, pid, words):
        hits = [dict(self.store.lookup(pets.mac(self.index_key, w))) for w in words[:3]]
        ids = {d: p for d, p in hits[0].items() if all(d in h for h in hits)}
        ok = {p: self.decide(pid, p) for p in set(ids.values())}
        return {d for d, p in ids.items() if ok[p]}
    def retrieve(self, pid, doc_id, policy):
        allow = self.decide(pid, policy)
        self.log.execute("INSERT INTO audit_log VALUES(?,?,?,?,?)", (pid, doc_id, "PERMIT" if allow else "DENY", "policy", self.clock()))
        if not allow: return None
        dept, nonce, blob, version, wrapped = self.store.fetch(doc_id)
        return keys.open_(self.ks.unwrap(dept, version, wrapped), doc_id, nonce, blob)

class M0(Gateway):
    """Cached-policy ABAC: decides on a local copy refreshed every T seconds and keeps using it between refreshes."""
    def refresh(self): self.subjects, self.policies = self.pa.snapshot()
    def decide(self, pid, policy): return authority.permits(self.policies[policy], self.subjects[pid])
