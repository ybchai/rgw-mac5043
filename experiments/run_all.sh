#!/usr/bin/env bash
# One command: build the environment, prepare the corpus, run the tests, run the M0 baseline.
#   bash experiments/run_all.sh                 synthetic corpus
#   bash experiments/run_all.sh data/maildir    Enron corpus (see data/README.md)
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PYTHON:-python3}
[ -d .venv ] || "$PY" -m venv .venv
PIP=.venv/bin/python; [ -x "$PIP" ] || PIP=.venv/Scripts/python.exe
"$PIP" -m pip install -q -r requirements.txt
export PYTHONPATH=src
"$PIP" -m rgw.pipeline prepare ${1:+--source "$1"}
"$PIP" -m pytest -q tests
"$PIP" -m rgw.pipeline baseline
