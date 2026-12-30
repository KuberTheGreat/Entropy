#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
.venv/bin/python -m entropy simulate --config configs/smoke.yaml --scenario normal --seed 42 "$@"
