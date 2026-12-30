#!/usr/bin/env bash
set -eo pipefail
cd "$(dirname "$0")/.."
shopt -s nullglob
dqn=(outputs/train_*/dqn.npz)
marl=(outputs/marl_*/marl.npz)
models=()
if (( ${#dqn[@]} )); then models+=(--dqn-model "${dqn[${#dqn[@]}-1]}"); fi
if (( ${#marl[@]} )); then models+=(--marl-model "${marl[${#marl[@]}-1]}"); fi
exec .venv/bin/python -m entropy serve "${models[@]}" "$@"
