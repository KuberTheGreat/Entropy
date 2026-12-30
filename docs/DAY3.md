# Day 3 · Centralized DQN versus two baselines

**Adaptive had the lowest mean waiting and most arrivals at every demand level.** The DQN reduced waiting versus fixed time in all 15 trials but beat adaptive on waiting in only one. During rush hour it also finished 3.6 fewer trips per run than fixed time. The experiment does not support replacing the adaptive controller.

## Training and evaluation

One centralized NumPy DQN selected a grid-wide green release rule every three seconds. It retained 6–25 second green bounds, 4 seconds of yellow and 2 seconds of all-red. See [architecture](ARCHITECTURE.md) for features, actions, reward and optimizer details. Action 0 reproduces the adaptive heuristic, so this measures learned selection among rules. It does not isolate learning from the underlying heuristics.

Training used SUMO 1.29.0, Python 3.11.18 and NumPy 2.4.6 on CPU. Seeds 1001–1030 ran in order, rotating low, normal and rush-hour demand ten times. Seed 1001 initialized the network and exploration generator. Each 600-second episode used one-second steps. Training produced 6,000 transitions and 5,937 optimizer updates. The final checkpoint was evaluated without exploration or further updates. Its SHA-256 is `44dabfdc44dbd4919477a31ebfe8a1e73eb92dbd30269b3305daa84c966ec8a9`.

The benchmark used seeds 11, 23, 42, 67 and 89 on each of the same three demand levels. These seeds were excluded from training but previously used for Day 2. Each trial began empty and ended at 600 seconds with no warm-up or drain. Within each triple the network, demand, YAML and input manifest were byte-identical. The audit verified all 6,144 completed trip durations against SUMO and checked all 15 checkpoint copies. No vehicle teleported. The greedy policy selected actions 0, 1 and 2 on 431, 2,004 and 565 intervals respectively. These are rule selections, not necessarily signal changes.

## Measured outcomes

Mean over five seeds per row. Queue is halted vehicles per non-internal lane. CO₂ is estimated over the observed interval. Trip time covers only completed journeys.

| Demand | Controller | Waiting (vehicle-s) | Arrived | Incomplete | Queue | Speed (m/s) | Trip (s) | CO₂ (kg) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| low | fixed_time | 5,672.4 | 41.2 | 18.8 | 0.197 | 4.22 | 185.5 | 18.80 |
| low | adaptive | 1,263.8 | 49.6 | 10.4 | 0.044 | 8.37 | 96.2 | 12.01 |
| low | dqn | 1,410.4 | 49.2 | 10.8 | 0.049 | 8.09 | 99.7 | 12.28 |
| normal | fixed_time | 17,526.4 | 120.0 | 60.0 | 0.609 | 4.04 | 190.0 | 58.73 |
| normal | adaptive | 6,857.8 | 143.2 | 36.8 | 0.238 | 6.80 | 117.0 | 42.04 |
| normal | dqn | 9,459.8 | 138.2 | 41.8 | 0.328 | 5.76 | 137.6 | 47.92 |
| rush-hour | fixed_time | 39,234.0 | 215.2 | 144.8 | 1.362 | 3.48 | 200.1 | 124.15 |
| rush-hour | adaptive | 21,697.4 | 260.6 | 99.4 | 0.753 | 5.28 | 143.6 | 98.61 |
| rush-hour | dqn | 34,378.8 | 211.6 | 148.4 | 1.194 | 3.66 | 183.1 | 120.33 |

DQN minus baseline waiting, with sample standard deviation across matched seed differences. Percentages divide the difference of means by the baseline mean. Negative values favor DQN.

| Demand | Baseline | Mean difference (vehicle-s) | SD (vehicle-s) | Change |
|---|---|---:|---:|---:|
| low | fixed_time | -4,262.0 | 519.4 | -75.14% |
| low | adaptive | +146.6 | 159.7 | +11.60% |
| normal | fixed_time | -8,066.6 | 894.3 | -46.03% |
| normal | adaptive | +2,602.0 | 570.3 | +37.94% |
| rush-hour | fixed_time | -4,855.2 | 1,481.7 | -12.37% |
| rush-hour | adaptive | +12,681.4 | 1,637.9 | +58.45% |

One fixed-time rush-hour vehicle had not departed at cutoff. Waiting excludes pre-insertion delay. Comparing completed trips alone would hide the rush-hour throughput loss. Results are conditional on one trained checkpoint, one grid, one synchronized fixed schedule and five traffic seeds. No convergence or generalization claim follows. Further single-agent experiments could compare multiple independent initializations, tune on separate validation traffic, and measure full journeys after demand ends.

## Reproduce locally

```bash
source .venv/bin/activate
python -m entropy train --episodes 30 --training-seed 1001
MODEL=outputs/train_20261229T100501.787446Z/dqn.npz
python -m entropy benchmark --model "$MODEL" --seeds 11 23 42 67 89
ROOT=outputs/benchmark_20261229T100629.375990Z
python scripts/audit_benchmark.py "$ROOT"
python -m entropy replay "$ROOT/normal/42/dqn" --gui
```

The paths identify the measured runs on this machine. Substitute newly printed folders after retraining. Training history is in training.csv. The benchmark contains runs.csv, dqn_vs_baselines.json, paired.json and the audited waiting_comparison.png. These local artifacts are ignored by Git.
