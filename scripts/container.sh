#!/bin/sh
set -eu
set -- --container
for model in dqn marl; do
    if [ -f "/models/$model.npz" ]; then
        set -- "$@" "--$model-model" "/models/$model.npz"
    fi
done
exec python -m entropy serve "$@"
