"""python -m rgw.pipeline prepare|baseline  [--source DIR]   (no --source: synthetic corpus)"""
import argparse, json, pickle, platform, sys, time
from pathlib import Path
import pandas as pd, pandera.pandas as pa
from . import experiment, ingest, keys, pets, store, synth

ROOT = Path(__file__).resolve().parents[2]; RES, VAR = ROOT / "results", ROOT / "var"
CFG = json.loads((ROOT / "configs/baseline.json").read_text())
CANON = pa.DataFrameSchema({"doc_id": pa.Column(str, unique=True), "owner_pid": pa.Column(str, pa.Check.str_matches(r"^psn[0-9a-f]{24}$")),
    "department": pa.Column(str, pa.Check.isin(ingest.DEPARTMENTS)), "classification": pa.Column(int, pa.Check.isin([1, 2, 3])), "period": pa.Column(str), "text": pa.Column(str)})

def prepare(source):
    c = CFG["corpus"]; t0 = time.time(); name = "enron" if source else "synthetic"; RES.mkdir(exist_ok=True)
    if not source: source = ROOT / "data/synthetic/maildir"; synth.build(source, c["mailboxes"], c["messages"], c["corpus_seed"])
    ks = keys.KeyService(VAR / "tb1/keys.json"); rows, counts = ingest.read(Path(source), c["mailboxes"], c["messages"] + 10**6 * (name == "synthetic"), c["corpus_seed"])
    docs, hits, k, dept = ingest.deidentify(rows, ks.secret("pseudonym"), c["corpus_seed"], CFG["pets"]["k"], CFG["pets"]["keywords_per_doc"])
    CANON.validate(pd.DataFrame(docs)); s = store.Store(VAR / "tb3/records.db", fresh=True); s.add(docs, ks); s.db.close()
    df = pd.DataFrame(docs); plain = sum(len(d["text"].encode()) for d in docs)
    prof = {"corpus": name, "counts": dict(counts), "mailboxes": int(df.owner.nunique()), "department_docs": df.department.value_counts().to_dict(), "classification_docs": {str(a): int(b) for a, b in df.classification.value_counts().sort_index().items()},
            "words_per_doc_median": float(df.text.str.split().str.len().median()), "masked": dict(hits), "k": k, "distinct_keywords": len({w for d in docs for w in d["keywords"]}),
            "storage_overhead": round((VAR / "tb3/records.db").stat().st_size / plain, 2), "prepare_seconds": round(time.time() - t0, 1)}
    if name == "synthetic":
        truth = json.loads((ROOT / "data/synthetic/truth.json").read_text()); left = {"planted": 0, "residual": 0, "residual_header_people_or_patterns": 0}
        for d in docs:
            for p in truth[d["mid"]]:
                left["planted"] += 1; miss = p in d["text"]; left["residual"] += miss; left["residual_header_people_or_patterns"] += miss and "Nakagawa" not in p
        prof["masking_check"] = left
    (RES / f"profile_{name}.json").write_text(json.dumps(prof, indent=1)); (VAR / "tb1/canonical.pkl").write_bytes(pickle.dumps((name, docs, dept)))
    print(json.dumps(prof, indent=1))

def baseline():
    name, docs, dept = pickle.loads((VAR / "tb1/canonical.pkl").read_bytes()); ks = keys.KeyService(VAR / "tb1/keys.json"); s = store.Store(VAR / "tb3/records.db")
    key = ks.secret("pseudonym"); sub, pol = experiment.population(dept, lambda x: pets.pseudonym(key, x), CFG["subjects"], CFG["corpus"]["corpus_seed"])
    chk = experiment.run(docs, sub, pol, s, ks, CFG, CFG["calibration_seed"], 0)
    print(f"zero-delay check (seed 0): oracle agreement {chk['oracle_agreement']:.4f}, URR {chk['URR']:.4f}, recall {chk['recall']:.4f}")
    out = []
    for seed in CFG["seeds"]:
        t = time.time(); x = experiment.run(docs, sub, pol, s, ks, CFG, seed, CFG["m0"]["refresh_s"]); x["run_seconds"] = time.time() - t; out.append(x)
        print(f"M0 seed {seed:2d}: URR {x['URR']:.3f}  EW mean {x['EW_mean']:.1f}s p95 {x['EW_p95']:.1f}s  ASR {x['ASR']:.4f}  recall {x['recall']:.4f}  p95 latency {x['latency_p95_ms']:.2f} ms  ({x['run_seconds']:.1f} s)", flush=True)
    df = pd.DataFrame(out); df.to_csv(RES / f"m0_{name}.csv", index=False)
    summ = {"corpus": name, "python": platform.python_version(), "zero_delay_check": chk, "mean": df.mean().round(4).to_dict(), "sd": df.std().round(4).to_dict()}
    (RES / f"m0_{name}_summary.json").write_text(json.dumps(summ, indent=1)); print("mean", {k: round(v, 4) for k, v in df.mean().items() if k != "seed"}); print("sd  ", {k: round(v, 4) for k, v in df.std().items() if k != "seed"})

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("step", choices=["prepare", "baseline"]); a.add_argument("--source"); a = a.parse_args()
    prepare(a.source) if a.step == "prepare" else baseline()
