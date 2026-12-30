# Day 5 · Backend verification

The local HTTP and WebSocket API ran four simultaneous headless SUMO simulations on identical input files. All four reproduced the Day 4 normal-demand seed 42 reference. This was a transport and reproducibility check on one matched case. Use [Day 4](DAY4.md) for the five-seed controller comparison.

## Live verification

Python 3.11, aiohttp 3.14.5 and SUMO 1.29.0 ran on the project Mac. The server loaded the Day 3 centralized DQN and Day 4 cooperative checkpoint. The verification client created a fixed-time session, replayed its inputs with the three other controllers and connected one WebSocket per session. Each session used 180 planned vehicles, one-second simulation steps, a 600-second horizon and requested 50× playback. The frame counts below exclude initial and control-only messages. They describe this test and are not a throughput guarantee.

| Controller | Advancing frames | Arrived | Incomplete | Waiting (vehicle-s) | Teleported |
|---|---:|---:|---:|---:|---:|
| Fixed time | 600 | 119 | 61 | 16,698 | 0 |
| Adaptive | 600 | 148 | 32 | 7,147 | 0 |
| DQN | 600 | 141 | 39 | 10,137 | 0 |
| MARL | 600 | 141 | 39 | 8,046 | 0 |

All 26 file comparisons passed byte for byte. The client checked grid.net.xml, demand.rou.xml, config.yaml, timeseries.csv, summary.json and completed_trips_s.json per controller and actions.json for the two learned policies. All vehicles departed. Incomplete journeys were still underway at the cutoff.

## Checks

- `python -m pytest -q -ra` passed all 36 tests in 41.19 seconds with zero skips.
- `./scripts/smoke_test.sh` completed 120 simulated seconds with 36 departures, three arrivals, 33 unfinished trips and zero teleports.
- API integration tests exercised four concurrent SUMO sessions, input validation, capacity limits, replay, geometry, browser origin checks, two listeners, disconnect and reconnect, manual stepping, speed changes, pause and resume, early stop, an injected step failure and shutdown of a paused SUMO child.
- `python -m pip check` reported no broken requirements.

## Reproduce

The following paths identify the measured local artifacts. After a fresh clone, generate checkpoints and a four-controller benchmark using the [README](../README.md) and substitute the resulting paths. Start in the activated project environment.

```bash
python -m entropy serve --port 18765 \
  --dqn-model outputs/train_20261229T100501.787446Z/dqn.npz \
  --marl-model outputs/marl_20261230T095440.025850Z/marl.npz
```

In another activated terminal run

```bash
python scripts/verify_api.py --port 18765 \
  --reference outputs/benchmark_20261230T095545.166037Z/normal/42
```

The test server was shut down after verification. See [API.md](API.md) for controls, data fields, retention, and local-only operating limits.
