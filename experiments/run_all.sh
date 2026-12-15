#!/usr/bin/env bash
# One command: build the environment, prepare the corpus, run the tests, run the M0 baseline.
#   bash experiments/run_all.sh                 synthetic corpus
#   bash experiments/run_all.sh data/maildir    Enron corpus (see data/README.md)
set -euo pipefail
cd "$(dirname "$0")/.."
# Find Python 3.12 or 3.13. On Windows "python3" may be only a Microsoft Store shortcut, so each candidate is tried.
if [ ! -x .venv/bin/python ] && [ ! -x .venv/Scripts/python.exe ]; then
  PY=""
  for c in "${PYTHON:-}" python3.13 python3.12 python3 python "$HOME/anaconda3/envs/rgw/python.exe" "$HOME/anaconda3/python.exe"; do
    [ -n "$c" ] && "$c" -c 'import sys; sys.exit(sys.version_info[:2] not in ((3, 12), (3, 13)))' >/dev/null 2>&1 && PY="$c" && break
  done
  [ -n "$PY" ] || { echo "Python 3.12 or 3.13 not found. Install it, or run: PYTHON=/path/to/python bash experiments/run_all.sh"; exit 1; }
  echo "Using $("$PY" --version) at $PY"
  "$PY" -m venv .venv
fi
PIP=.venv/bin/python; [ -x "$PIP" ] || PIP=.venv/Scripts/python.exe
"$PIP" -m pip install -q -r requirements.txt
export PYTHONPATH=src
"$PIP" -m rgw.pipeline prepare ${1:+--source "$1"}
"$PIP" -m pytest -q tests
"$PIP" -m rgw.pipeline baseline
