"""Seeded workload, attacks A1 and A2, and metrics on a simulated clock (latency uses the real clock)."""
import heapq, random, time
from itertools import count
import numpy as np
from . import authority, gateway

def population(dept_of, pid_of, cfg, seed):
    """Mailbox owners become staff; extra synthetic staff, auditors and contractors are added. All attributes are invented."""
    r = random.Random(seed); s = {}
    def add(pid, role, dept): s[pid] = {"role": role, "department": dept, "clearance": r.choices([1, 2, 3], [4, 4, 2])[0], "active": True, "version": 1}
    for box in sorted(dept_of): add(pid_of(box), "staff", dept_of[box])
    depts = sorted(set(dept_of.values()))
    for role, n in (("staff", cfg["extra_staff"]), ("auditor", cfg["extra_auditors"]), ("contractor", cfg["extra_contractors"])):
        for i in range(n): add(pid_of(f"{role}-{i}"), role, r.choice(depts))
    p = {f"{d}:{c}": {"department": d, "clearance": c, "roles": ["auditor"], "version": 1} for d in depts for c in (1, 2, 3)}
    return s, p

def run(docs, subjects, policies, store, ks, cfg, seed, refresh):
    """refresh > 0: M0 with that period. refresh == 0: M0 refreshed before every decision (oracle-agreement check)."""
    w = cfg["workload"]; r = random.Random(seed); now = [0.0]; q = []; n = count()
    pa = authority.Authority(subjects, policies); g = gateway.M0(pa, store, ks, lambda: now[0]); g.refresh()
    at = lambda t, f: heapq.heappush(q, (t, next(n), f))
    by_policy, by_word = {}, {}
    for d in docs:
        by_policy.setdefault(f"{d['department']}:{d['classification']}", []).append(d)
        for k in d["keywords"]: by_word.setdefault(k, []).append(d)
    pol = {d["doc_id"]: f"{d['department']}:{d['classification']}" for d in docs}
    words = sorted(by_word); weight = [len(by_word[x]) for x in words]; pids = list(subjects); end = w["duration_s"] + w["attack_window_s"]
    agree, legit, rec, prec, lat, events = [], [], [], [], [], []
    def fresh():
        if refresh == 0: g.refresh()
    if refresh:
        t = r.uniform(0, refresh)
        while t < end: at(t, g.refresh); t += refresh
    def request():
        fresh(); pid = r.choice(pids); word = r.choices(words, weight)[0]
        want = {d["doc_id"] for d in by_word[word] if pa.decide(pid, pol[d["doc_id"]])}
        t0 = time.perf_counter(); got = g.search(pid, [word]); doc = r.choice(by_word[word])["doc_id"]; out = g.retrieve(pid, doc, pol[doc]); lat.append((time.perf_counter() - t0) * 1e3)
        right = pa.decide(pid, pol[doc]); agree.append((out is not None) == right)
        if right: legit.append(out is not None)
        if want: rec.append(len(got & want) / len(want))
        if got: prec.append(len(got & want) / len(got))
    t = 0.0
    while (t := t + r.expovariate(w["requests_per_s"])) < end: at(t, request)
    def revoke(kind, used):
        cand = [p for p in pids if p not in used and pa.subjects[p]["active"] and any(pa.decide(p, x) for x in by_policy)]
        r.shuffle(cand)
        for pid in cand:
            before = [x for x in sorted(by_policy) if pa.decide(pid, x)]; a = pa.subjects[pid]
            if kind == "user": target, change = pid, {"active": False}
            elif kind == "attribute": target, change = pid, {"clearance": max(pa.policies[x]["clearance"] for x in before) - 1}
            else:
                target = before[-1]; change = {"clearance": a["clearance"] + 1}
            pa.revoke(kind, target, change, now[0]); lost = [x for x in before if not pa.decide(pid, x)]
            if lost: break
        used.add(pid); doc = r.choice(by_policy[r.choice(lost)]); word = r.choice(doc["keywords"])
        e = {"kind": kind, "role": a["role"], "t": now[0], "A1": [], "A2": [], "last": 0.0}; events.append(e)
        def attack(i):
            fresh(); name = "A1" if i % 2 == 0 else "A2"; p = pol[doc["doc_id"]]
            if name == "A1": ok = doc["doc_id"] in g.search(pid, [word]) and g.retrieve(pid, doc["doc_id"], p) is not None   # replay old credential
            else: ok = g.retrieve(pid, doc["doc_id"], p) is not None                                                          # replay old handle
            agree.append(not ok); e[name].append(ok)
            if ok: e["last"] = now[0] - e["t"]
        for i in range(round(w["attack_window_s"] / w["attack_interval_s"])): at(now[0] + i * w["attack_interval_s"], lambda i=i: attack(i))
    kinds = ["user"] * 10 + ["attribute"] * 8 + ["policy"] * 2; r.shuffle(kinds); used = set()
    for kind, t in zip(kinds[:w["revocations"]], sorted(r.uniform(5, w["duration_s"]) for _ in kinds)): at(t, lambda kind=kind: revoke(kind, used))
    while q: now[0], _, f = heapq.heappop(q); f()
    m = lambda x: float(np.mean(x)); ew = [e["last"] for e in events]
    out = {"seed": seed, "URR": m([x for e in events for a in ("A1", "A2") for x in e[a]]), "URR_A1": m([x for e in events for x in e["A1"]]), "URR_A2": m([x for e in events for x in e["A2"]]),
           "EW_mean": m(ew), "EW_p95": float(np.percentile(ew, 95)), "ASR": m(legit), "recall": m(rec), "precision": m(prec), "oracle_agreement": m(agree),
           "latency_p50_ms": float(np.percentile(lat, 50)), "latency_p95_ms": float(np.percentile(lat, 95)), "attempts": sum(len(e["A1"]) + len(e["A2"]) for e in events), "requests": len(lat)}
    for role in ("staff", "auditor", "contractor"): out["EW_" + role] = m([e["last"] for e in events if e["role"] == role] or [float("nan")])
    return out
