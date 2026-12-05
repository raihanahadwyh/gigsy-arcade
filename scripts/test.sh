#!/usr/bin/env bash
# Run every service's tests with the practice model, then the evaluation harness.
set -euo pipefail
cd "$(dirname "$0")/.."
for svc in gateway mystery kitchen quiz; do
  echo "==> $svc tests"
  (cd "$svc" && .venv/bin/python -m pytest -q tests)
done
gateway/.venv/bin/python evals/run.py --model fake
gateway/.venv/bin/python evals/model_switch_check.py
