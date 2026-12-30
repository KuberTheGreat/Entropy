#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ "$(uname -s)" == Darwin && -z "${DISPLAY:-}" && ! -S /tmp/.X11-unix/X0 ]]; then
  open -a XQuartz
  for attempt in {1..40}; do
    [[ -S /tmp/.X11-unix/X0 ]] && break
    sleep .25
  done
fi
exec .venv/bin/python -m entropy simulate --config configs/demo.yaml --gui \
  --controller adaptive --scenario rush-hour --delay-ms 30 "$@"
