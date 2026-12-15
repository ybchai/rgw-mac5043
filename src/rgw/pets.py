"""Privacy controls applied inside TB1, before anything is stored downstream."""
import hmac, hashlib, re
from collections import Counter

EMAIL = re.compile(r"[\w.+'-]+@[\w-]+(?:\.[\w-]+)+")
NOTES = re.compile(r"[\w.'-]+(?: [\w.'-]+){0,3}(?:/[\w-]+)+@\w+")          # Lotus Notes style: Jane Q Doe/HOU/ECT@ECT
PHONE = re.compile(r"(?<!\d)(?:\+?\d{1,3}[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]\d{3}[ .-]\d{4}(?!\d)")
NATIONAL_ID = re.compile(r"(?<!\d)(?:\d{3}-\d{2}-\d{4}|\d{6}-\d{2}-\d{4})(?!\d)")   # US SSN, Malaysian IC

def mac(key: bytes, value: str) -> str:
    return hmac.new(key, value.strip().lower().encode(), hashlib.sha256).hexdigest()

def pseudonym(key: bytes, identifier: str) -> str:
    return "psn" + mac(key, identifier)[:24]

WORD = re.compile(r"[A-Za-z][\w'-]*")

def name_set(raw):
    """Full names seen in headers, as lower-case word tuples. 'Doe, Jane' is turned round."""
    out = set()
    for n in raw:
        n = re.sub(r"<[^>]*>|[\"]", " ", n)
        if n.count(",") == 1: a, b = n.split(","); n = f"{b} {a}"
        for part in n.split(","):
            w = tuple(x.lower() for x in WORD.findall(part))
            if len(w) in (2, 3) and "@" not in part and len(w[0]) > 1 and len(w[-1]) > 1: out.add(w); out.add((w[0], w[-1]))
    return out

def mask_names(text, key, names):
    words = list(WORD.finditer(text)); out, pos, i, hits = [], 0, 0, 0
    while i < len(words):
        for size in (3, 2):
            w = words[i:i + size]; t = tuple(x.group().lower() for x in w)
            if len(w) == size and t in names and w[-1].end() - w[0].start() <= sum(map(len, t)) + 2 * size:
                out += [text[pos:w[0].start()], f"[name:{pseudonym(key, t[0] + ' ' + t[-1])[:11]}]"]; pos = w[-1].end(); i += size; hits += 1; break
        else: i += 1
    return "".join(out) + text[pos:], hits

def mask(text: str, key: bytes, names) -> tuple[str, Counter]:
    """Replace identifiers by consistent keyed pseudonyms, so a reader can still follow who is who."""
    hits = Counter()
    for kind, rx in (("email", NOTES), ("email", EMAIL), ("national_id", NATIONAL_ID), ("phone", PHONE)):
        def sub(m, kind=kind): hits[kind] += 1; return f"[{kind}:{pseudonym(key, m.group())[:11]}]"
        text = rx.sub(sub, text)
    text, hits["name"] = mask_names(text, key, names); return text, hits

def generalise(rows, k: int, limit=0.05):
    """Coarsen creation date month -> quarter -> year. Documents left in a (department, classification, period)
    class smaller than k lose their date ("*"). Take the finest level that suppresses at most `limit` of documents."""
    f = [lambda d: f"{d.year}-{d.month:02d}", lambda d: f"{d.year}-Q{(d.month + 2) // 3}", lambda d: str(d.year), lambda d: "*"]
    cls = lambda r: (r["department"], r["classification"], r["period"])
    raw = min(Counter((r["department"], r["classification"], r["date"].isoformat()) for r in rows).values()); first = None
    for name, g in zip(("month", "quarter", "year", "suppressed"), f):
        for r in rows: r["period"] = g(r["date"])
        size = Counter(map(cls, rows)); first = first or min(size.values()); drop = set()
        for group in {c[:2] for c in size}:                     # drop the smallest classes first, until the dropped ones hide each other
            hidden = 0
            for n, c in sorted((n, c) for c, n in size.items() if c[:2] == group):
                if n >= k and (hidden == 0 or hidden >= k): break
                drop.add(c); hidden += n
        small = [r for r in rows if cls(r) in drop]
        for r in small: r["period"] = "*"
        final = min(Counter(map(cls, rows)).values())
        if name == "suppressed" or (final >= k and len(small) <= limit * len(rows)): break
    return {"k_exact_date": raw, "k_month": first, "k_final": final, "level": name, "dates_suppressed": sum(r["period"] == "*" for r in rows)}
