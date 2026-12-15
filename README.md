# Revocation-aware retrieval gateway (MAC5043)

Chai Yan Bin, 26058602. Problem: attribute-based encrypted search offers revocation, but the reviewed studies do not measure how long a revoked user can still retrieve records. This project measures and bounds that exposure.

## Set up and run (one command)

    bash experiments/run_all.sh                 # synthetic corpus
    bash experiments/run_all.sh data/maildir    # Enron corpus, see data/README.md

Needs Python 3.12 or 3.13. The script creates `.venv`, installs pinned versions, prepares the corpus, runs the acceptance tests and runs the M0 baseline. On Windows use Git Bash.

## Expected output

`results/profile_<corpus>.json` (dataset profile and masking counts), `results/m0_<corpus>.csv` (one row per seed), `results/m0_<corpus>_summary.json`. Seeds are fixed, so everything except latency and run time repeats exactly.

## Layout

| Path | Content |
|---|---|
| `src/rgw/ingest.py`, `pets.py` | Parsing, de-duplication, pseudonymisation, masking, generalisation |
| `src/rgw/keys.py`, `store.py` | Key service, envelope encryption, encrypted store and keyed index |
| `src/rgw/authority.py`, `gateway.py` | Policy Authority and oracle; gateway with model M0 |
| `src/rgw/experiment.py`, `pipeline.py` | Workload, attacks A1 and A2, metrics; command line |
| `configs/` | Seeds and all parameters |
| `compliance/` | ROPA, DPIA and later verification logs |

Not built yet: M1, M2, key rotation (E3), outage injection, data-subject request handler, HTTP layer.

`var/` holds keys, the de-identified working copy (TB1) and databases. It is git-ignored and must never be committed.

## AI assistance

The code in this repository was generated with Claude (Anthropic, Opus 5.5) from the design in Assignment 1. Reviewed by: [name, date after review].
