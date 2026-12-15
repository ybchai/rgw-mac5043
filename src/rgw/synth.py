"""Synthetic corpus in the Enron maildir layout (<mailbox>/<folder>/<n>), RFC 5322 text.
No real person is represented. truth.json lists the planted identifiers so masking can be scored."""
import json, random, shutil
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path

FIRST = "Aiko Ben Carla Dmitri Elena Farid Grace Hugo Ines Jamal Keiko Liam Mei Nadia Omar Priya Quentin Rosa Samir Tara Umar Vera Wafa Xavier Yusuf Zara".split()
LAST = "Abbott Brandt Castell Dorsey Eklund Fontane Garrick Holloway Ibarra Jessop Kirkland Lindqvist Marchetti Norwood Okafor Pemberton Quillen Rastogi Sandoval Thackeray Underhill Varga Whitlock Yarrow Zielinski".split()
TOPICS = {
 "finance": "invoice ledger audit budget forecast margin accrual payment credit exposure variance quarter".split(),
 "legal": "contract clause liability indemnity counsel filing dispute settlement waiver statute amendment licence".split(),
 "trading": "position hedge swap curve volume counterparty spread delivery nomination strike volatility settlement".split(),
 "operations": "pipeline maintenance outage schedule capacity inspection vendor shipment compressor safety turbine permit".split()}
COMMON = "please review attached summary before meeting tomorrow regarding update status project team deadline report figures confirm discuss".split()

def build(out: Path, mailboxes: int, messages: int, seed: int):
    r = random.Random(seed)
    shutil.rmtree(out, ignore_errors=True)
    names = r.sample([(f, l) for f in FIRST for l in LAST], mailboxes + 60)
    owners, outsiders = names[:mailboxes], names[mailboxes:]
    addr = lambda n: f"{n[0]}.{n[1]}@example.com".lower()
    start, truth, counters, saved = datetime(2000, 1, 3, tzinfo=timezone.utc), {}, {}, []
    def write(box, folder, text, enc="utf-8"):
        d = out / box / folder; d.mkdir(parents=True, exist_ok=True)
        counters[d] = counters.get(d, 0) + 1
        (d / f"{counters[d]}.").write_bytes(text.encode(enc, "replace"))
    mid = 0
    def next_id():
        nonlocal mid; mid += 1; return f"<{mid}.{seed}@example.com>"
    for _ in range(messages):
        o = r.choice(owners); to = r.choice([n for n in names if n != o])
        topic = r.choice(list(TOPICS)); words = r.choices(TOPICS[topic], k=r.randint(12, 40)) + r.choices(COMMON, k=r.randint(10, 40))
        r.shuffle(words); body = " ".join(words); pii = []
        if r.random() < .6: body += f"\nThanks,\n{o[0]} {o[1]}"; pii.append(f"{o[0]} {o[1]}")
        if r.random() < .3: body += f"\nCopy {addr(to)} on the reply."; pii.append(addr(to))
        if r.random() < .25: p = f"713-555-{r.randint(1000, 9999)}"; body += f"\nCall me on {p}."; pii.append(p)
        if r.random() < .15:                      # a third party who never appears in a header
            t = f"{r.choice(FIRST)} Nakagawa-{r.choice(LAST)}"; body += f"\nSpoke to {t} about this."; pii.append(t)
        if r.random() < .05: t = f"{to[0]} {to[1]}/HOU/ECT@ECT"; body += f"\nForwarded by {t}"; pii.append(t)
        if r.random() < .02: body += "\nCaf\u00e9 at noon."
        when = start + timedelta(minutes=r.randint(0, 60 * 24 * 720)); i = next_id()
        head = (f"Date: {format_datetime(when)}\nFrom: {addr(o)}\nTo: {addr(to)}\nSubject: {topic} {r.choice(TOPICS[topic])}\n"
                f"X-From: {o[0]} {o[1]}\nX-To: {to[0]} {to[1]}\n\n")
        box = f"{o[1]}-{o[0][0]}".lower(); write(box, r.choice(["sent", "inbox", "projects"]), f"Message-ID: {i}\n{head}{body}\n", "latin-1")
        truth[i] = pii; saved.append((box, head, body, pii))
    for box, head, body, pii in r.sample(saved, messages // 25):      # folder copies: same text, new Message-ID
        i = next_id(); write(box, "all_documents", f"Message-ID: {i}\n{head}{body}\n"); truth[i] = pii
    for n in range(messages // 200):                                   # damaged records
        box, head, body, _ = r.choice(saved)
        write(box, "inbox", (f"{head}{body}\n" if n % 2 else f"Message-ID: {next_id()}\nFrom: x@example.com\nDate: not a date\n\n{body}\n"))
    (out.parent / "truth.json").write_text(json.dumps(truth))
