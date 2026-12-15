"""Maildir -> canonical documents. Works on the CMU Enron layout and on the synthetic corpus."""
import email, hashlib, math, os, random, re
from collections import Counter
from datetime import timezone
from email.utils import parsedate_to_datetime, getaddresses
from pathlib import Path
from . import pets

DEPARTMENTS = ["finance", "legal", "trading", "operations"]
LEVELS = {1: "internal", 2: "confidential", 3: "restricted"}
STOP = set("the and for you your with that this from have are was were will not but all can has had our out any its they their please would about there been which more when what".split())

def mail_files(box: Path):
    """Every file in a mailbox, in the same order on every system. Enron files are named '1.', '2.' and so on.
    Windows drops a final dot unless the path starts with \\\\?\\, and it sorts names without regard to case."""
    root = os.path.abspath(box); out = []
    if os.name == "nt": root = "\\\\?\\" + root
    for folder, _, names in os.walk(root):
        for n in names:
            parts = [p for p in folder[len(root):].split(os.sep) if p] + [n.replace("\uf02e", ".")]
            if parts[-1].isdigit(): parts[-1] += "."             # dot lost while unpacking
            out.append((parts, os.path.join(folder, n)))
    return [path for _, path in sorted(out)]

def read(source: Path, mailboxes: int, limit: int, seed: int):
    """Pick mailboxes and messages with a seed, parse them, and count every rejected record."""
    r = random.Random(seed); boxes = sorted((p for p in source.iterdir() if p.is_dir()), key=lambda p: p.name)
    boxes = sorted(r.sample(boxes, min(mailboxes, len(boxes))), key=lambda p: p.name)
    files = [(b.name, f) for b in boxes for f in mail_files(b)]
    r.shuffle(files); rows, seen_id, seen_text, n = [], set(), set(), Counter()
    for box, f in files:
        if len(rows) >= limit: break
        n["input"] += 1; raw = open(f, "rb").read()
        try: text = raw.decode("utf-8")
        except UnicodeDecodeError: text = raw.decode("latin-1"); n["decoded_latin1"] += 1
        m = email.message_from_string(text); mid = (m["Message-ID"] or "").strip()
        if not mid: n["rejected_no_id"] += 1; continue
        try: d = parsedate_to_datetime(m["Date"]).astimezone(timezone.utc).date()
        except Exception: n["rejected_bad_date"] += 1; continue
        if not 1997 <= d.year <= 2003: n["rejected_date_range"] += 1; continue
        body = m.get_payload() if not m.is_multipart() else "\n".join(str(p.get_payload()) for p in m.walk() if not p.is_multipart())
        if not body.strip(): n["rejected_empty"] += 1; continue
        digest = hashlib.sha256("|".join([m["From"] or "", str(d), m["Subject"] or "", " ".join(body.split())]).encode()).digest()
        if mid in seen_id: n["duplicate_id"] += 1; continue
        if digest in seen_text: n["duplicate_text"] += 1; continue
        seen_id.add(mid); seen_text.add(digest)
        people = [x for h in ("From", "To", "Cc") for x in getaddresses([str(m[h] or "")])]
        names = [p[0] for p in people if p[0]] + [m["X-From"] or "", m["X-To"] or ""]
        names += [" ".join(a.split("@")[0].split(".")) for _, a in people if a.count(".") >= 2]
        rows.append({"mid": mid, "mailbox": box, "date": d, "subject": m["Subject"] or "", "body": body, "names": names})
    n["stored"] = len(rows); return rows, n

def deidentify(rows, key: bytes, seed: int, k: int, top: int):
    """Minimise fields, pseudonymise, mask free text, generalise dates, extract keywords."""
    r = random.Random(seed); dept = {b: DEPARTMENTS[i % 4] for i, b in enumerate(r.sample(sorted({x["mailbox"] for x in rows}), len({x["mailbox"] for x in rows})))}
    names = pets.name_set(n for x in rows for n in x["names"]); parts = {w for n in names for w in n}; hits = Counter(); docs = []
    for i, x in enumerate(rows):
        text, h = pets.mask(x["subject"] + "\n" + x["body"], key, names); hits += h
        docs.append({"doc_id": f"d{i:06d}", "owner": x["mailbox"], "owner_pid": pets.pseudonym(key, x["mailbox"]), "department": dept[x["mailbox"]],
                     "classification": r.choices([1, 2, 3], [6, 3, 1])[0], "date": x["date"], "text": text, "mid": x["mid"]})
    kres = pets.generalise(docs, k); bags = []
    for d in docs:
        clean = re.sub(r"\[\w+:psn\w+\]", " ", d["text"]).lower()
        bags.append(Counter(w for w in re.findall(r"[a-z]{4,20}", clean) if w not in STOP and w not in parts))
    df = Counter(w for b in bags for w in b)
    for d, b in zip(docs, bags):
        d["keywords"] = sorted(b, key=lambda w: (-b[w] * math.log((1 + len(docs)) / df[w]), w))[:top]
        del d["date"]                                   # exact date never leaves TB1
    return docs, hits, kres, dept
