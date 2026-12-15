"""Small measurements behind two tool scores. Results depend on the machine."""
import os, time
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
def rate(f, n=20000):
    t = time.perf_counter()
    for _ in range(n): f()
    return (time.perf_counter() - t) / n * 1e6
m = os.urandom(2048); k = os.urandom(32); n = os.urandom(12); a = AESGCM(k); c = a.encrypt(n, m, None)
print(f"cryptography AES-256-GCM, 2 KB: encrypt {rate(lambda: a.encrypt(n, m, None)):.1f} us, decrypt {rate(lambda: a.decrypt(n, c, None)):.1f} us")
try:
    from nacl.secret import SecretBox; b = SecretBox(k); x = b.encrypt(m); print(f"PyNaCl SecretBox (XSalsa20-Poly1305), 2 KB: encrypt {rate(lambda: b.encrypt(m)):.1f} us, decrypt {rate(lambda: b.decrypt(x)):.1f} us")
except ImportError: print("PyNaCl not installed")
import sys; sys.path.insert(0, "src"); from rgw.authority import permits
rule = {"department": "legal", "clearance": 2, "roles": ["auditor"]}; s = {"department": "legal", "clearance": 2, "role": "staff", "active": True}
print(f"own evaluator: {rate(lambda: permits(rule, s)):.2f} us per decision")
try:
    import casbin, tempfile; d = tempfile.mkdtemp()
    open(d + "/m", "w").write("[request_definition]\nr = sub, obj\n[policy_definition]\np = dept, cl\n[policy_effect]\ne = some(where (p.eft == allow))\n[matchers]\nm = r.sub.active && r.sub.clearance >= r.obj.clearance && (r.sub.department == r.obj.department || r.sub.role == 'auditor')\n"); open(d + "/p", "w").write("p, x, y\n")
    class O:
        def __init__(s, d): s.__dict__.update(d)
    e = casbin.Enforcer(d + "/m", d + "/p"); R, S = O(rule), O(s); assert e.enforce(S, R); print(f"Casbin: {rate(lambda: e.enforce(S, R), 2000):.1f} us per decision")
except ImportError: print("casbin not installed")
