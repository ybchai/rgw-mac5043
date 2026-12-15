"""TB3 record store and index. The provider sees ciphertext, wrapped keys and keyed tokens only."""
import os, sqlite3
from pathlib import Path
from . import keys, pets

SCHEMA = """
CREATE TABLE document(doc_id TEXT PRIMARY KEY, policy_id TEXT, owner_pid TEXT, department TEXT, classification INT, period TEXT, nonce BLOB, ciphertext BLOB);
CREATE TABLE wrapped_key(doc_id TEXT PRIMARY KEY REFERENCES document, kek_id TEXT, kek_version INT, wrapped_dek BLOB);
CREATE TABLE keyword_index(token TEXT, doc_id TEXT REFERENCES document, index_version INT, PRIMARY KEY(token, doc_id)) WITHOUT ROWID;
CREATE INDEX doc_policy ON document(policy_id); CREATE INDEX key_version ON wrapped_key(kek_id, kek_version);"""

class Store:
    def __init__(self, path: Path, fresh=False):
        if fresh and path.exists(): path.unlink()
        path.parent.mkdir(parents=True, exist_ok=True); self.db = sqlite3.connect(path)
        if fresh: self.db.executescript(SCHEMA)
    def add(self, docs, ks: keys.KeyService):
        ik = ks.secret("index")
        with self.db:
            for d in docs:
                dek = os.urandom(32); nonce, blob = keys.seal(dek, d["doc_id"], d["text"]); v, w = ks.wrap(d["department"], dek)
                self.db.execute("INSERT INTO document VALUES(?,?,?,?,?,?,?,?)", (d["doc_id"], policy_id(d), d["owner_pid"], d["department"], d["classification"], d["period"], nonce, blob))
                self.db.execute("INSERT INTO wrapped_key VALUES(?,?,?,?)", (d["doc_id"], d["department"], v, w))
                self.db.executemany("INSERT INTO keyword_index VALUES(?,?,1)", [(pets.mac(ik, k), d["doc_id"]) for k in d["keywords"]])
    def lookup(self, token):
        return self.db.execute("SELECT i.doc_id, d.policy_id FROM keyword_index i JOIN document d USING(doc_id) WHERE token=?", (token,)).fetchall()
    def fetch(self, doc_id):
        return self.db.execute("SELECT department, nonce, ciphertext, kek_version, wrapped_dek FROM document JOIN wrapped_key USING(doc_id) WHERE doc_id=?", (doc_id,)).fetchone()

def policy_id(d): return f"{d['department']}:{d['classification']}"
