"""Acceptance tests that can already run. Each name starts with the requirement it checks."""
import json, pickle, re, sqlite3, subprocess
from pathlib import Path
import pytest
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.keywrap import InvalidUnwrap
from rgw import authority, gateway, keys, pets, store

ROOT = Path(__file__).resolve().parents[1]
@pytest.fixture(scope="module")
def env():
    name, docs, dept = pickle.loads((ROOT / "var/tb1/canonical.pkl").read_bytes())
    return {"name": name, "docs": docs, "ks": keys.KeyService(ROOT / "var/tb1/keys.json"), "store": store.Store(ROOT / "var/tb3/records.db")}

def test_FR1_counts_balance(env):
    n = json.loads((ROOT / f"results/profile_{env['name']}.json").read_text())["counts"]
    assert n["input"] == n["stored"] + sum(v for k, v in n.items() if k.startswith(("rejected", "duplicate")))
    assert len({d["mid"] for d in env["docs"]}) == n["stored"]
def test_FR2_round_trip(env):
    for d in env["docs"][:500]:
        dept, nonce, blob, v, w = env["store"].fetch(d["doc_id"]); assert keys.open_(env["ks"].unwrap(dept, v, w), d["doc_id"], nonce, blob) == d["text"]
    assert env["store"].db.execute("SELECT count(*) FROM document WHERE doc_id NOT IN (SELECT doc_id FROM wrapped_key)").fetchone()[0] == 0
def test_FR3_search_equals_plaintext(env):
    pol = {store.policy_id(d): {"department": d["department"], "clearance": 1, "roles": ["tester"], "version": 1} for d in env["docs"]}
    pa = authority.Authority({"t": {"role": "tester", "department": "", "clearance": 3, "active": True, "version": 1}}, pol)
    g = gateway.M0(pa, env["store"], env["ks"], lambda: 0.0); g.refresh()
    for d in env["docs"][:100]:
        for q in (d["keywords"][:1], d["keywords"][:2], d["keywords"][:3]):
            assert g.search("t", q) == {x["doc_id"] for x in env["docs"] if set(q) <= set(x["keywords"])}
def test_PR1_no_direct_identifiers_downstream(env):
    cells = [str(c) for t in ("document", "wrapped_key", "keyword_index") for row in env["store"].db.execute(f"SELECT * FROM {t}") for c in row if isinstance(c, (str, int))]
    owners = {d["owner"] for d in env["docs"]}
    assert not [c for c in cells if pets.EMAIL.search(c) or pets.PHONE.search(c) or c in owners]
    assert not [d for d in env["docs"] if pets.EMAIL.search(d["text"])]                     # masked text, before encryption
def test_PR2_wrong_key_fails(env):
    d = env["docs"][0]; dept, nonce, blob, v, w = env["store"].fetch(d["doc_id"])
    with pytest.raises(InvalidTag): keys.open_(b"\0" * 32, d["doc_id"], nonce, blob)
    with pytest.raises(InvalidUnwrap): keys.aes_key_unwrap(b"\0" * 32, w)
    with pytest.raises(InvalidTag): keys.open_(env["ks"].unwrap(dept, v, w), "another-doc", nonce, blob)   # ciphertext bound to its ID
def test_PR5_PR6_audit_schema(env):
    g = gateway.M0(None, env["store"], env["ks"], lambda: 0.0)
    assert [c[1] for c in g.log.execute("PRAGMA table_info(audit_log)")] == ["subject_pid", "doc_id", "decision", "reason", "ts"]
def test_k_threshold(env):
    from collections import Counter
    assert min(Counter((d["department"], d["classification"], d["period"]) for d in env["docs"]).values()) >= 5
def test_no_secrets_tracked():
    ignored = (ROOT / ".gitignore").read_text().split(); assert {"var/", ".env", "data/*", "*.key"} <= set(ignored)
