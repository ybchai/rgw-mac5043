"""Software key service (TB1). Holds the HMAC keys and versioned department KEKs; wraps and unwraps DEKs."""
import base64, json, os
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.keywrap import aes_key_wrap, aes_key_unwrap

class KeyService:
    def __init__(self, path: Path):
        self.path = path
        if path.exists(): s = json.loads(path.read_text())
        else:
            path.parent.mkdir(parents=True, exist_ok=True); new = lambda: base64.b64encode(os.urandom(32)).decode()
            s = {"pseudonym": new(), "index": new(), "credential": new(), "kek": {}}
        self.state = s; self._save()
    def _save(self):
        fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f: json.dump(self.state, f)
    def secret(self, name): return base64.b64decode(self.state[name])
    def current(self, dept):
        if dept not in self.state["kek"]: self.rotate(dept)
        return max(map(int, self.state["kek"][dept]))
    def rotate(self, dept):
        v = self.state["kek"].setdefault(dept, {}); n = max(map(int, v), default=0) + 1
        v[str(n)] = base64.b64encode(os.urandom(32)).decode(); self._save(); return n
    def kek(self, dept, version): return base64.b64decode(self.state["kek"][dept][str(version)])
    def wrap(self, dept, dek): v = self.current(dept); return v, aes_key_wrap(self.kek(dept, v), dek)
    def unwrap(self, dept, version, wrapped): return aes_key_unwrap(self.kek(dept, version), wrapped)

def seal(dek, doc_id, text):
    nonce = os.urandom(12); return nonce, AESGCM(dek).encrypt(nonce, text.encode(), doc_id.encode())
def open_(dek, doc_id, nonce, blob): return AESGCM(dek).decrypt(nonce, blob, doc_id.encode()).decode()
