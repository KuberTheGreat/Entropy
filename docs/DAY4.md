# Day 4 · Cooperative traffic control

**Cooperative control reduced waiting against fixed time on all 15 trials and against centralized DQN on 13.** It beat adaptive on 6 of 15. Adaptive had lower mean waiting under low and normal demand. Rush-hour waiting was effectively tied, with a 2 vehicle-second difference out of roughly 21,700. Adaptive completed 3.8 more rush-hour trips per run on average.

## Protocol

Nine signal agents shared a Q-network and exchanged queue and volume messages with immediate neighbors. Each agent selected its own green release rule every three seconds. [Architecture](ARCHITECTURE.md) describes the features, reward, optimizer and safety limits. Training used 30 episodes, seeds 1001 through 1030, rotating low, normal and rush-hour traffic. The training schedule matched the Day 3 DQN. It generated 6,000 joint decisions, 54,000 agent transitions and 5,993 optimizer updates. The final checkpoint was used without exploration.

Evaluation used Python 3.11.18, NumPy 2.4.6 and SUMO 1.29.0. Each of five held-out seeds (11, 23, 42, 67, 89) ran under all four controllers for each of the three demand levels. Each run began empty and stopped at 600 seconds in one-second steps without a drain period. Demand was 60, 180 and 360 planned vehicles respectively. These seeds were previously used for baseline evaluation. No training seed was used for evaluation.

## Results

Each row is a mean across five traffic seeds. Waiting covers observed halted vehicle-seconds, including vehicles still in the network. Queue is halted vehicles per road lane. Trip time covers finishers only. CO₂ is modeled over the observed horizon.

| Traffic | Controller | Waiting (vehicle-s) | Arrived | Incomplete | Queue | Speed (m/s) | Trip (s) | CO₂ (kg) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| low | fixed_time | 5,672.4 | 41.2 | 18.8 | 0.197 | 4.22 | 185.5 | 18.80 |
| low | adaptive | 1,263.8 | 49.6 | 10.4 | 0.044 | 8.37 | 96.2 | 12.01 |
| low | dqn | 1,410.4 | 49.2 | 10.8 | 0.049 | 8.09 | 99.7 | 12.28 |
| low | marl | 1,328.0 | 48.8 | 11.2 | 0.046 | 8.25 | 97.7 | 12.12 |
| normal | fixed_time | 17,526.4 | 120.0 | 60.0 | 0.609 | 4.04 | 190.0 | 58.73 |
| normal | adaptive | 6,857.8 | 143.2 | 36.8 | 0.238 | 6.80 | 117.0 | 42.04 |
| normal | dqn | 9,459.8 | 138.2 | 41.8 | 0.328 | 5.76 | 137.6 | 47.92 |
| normal | marl | 7,169.6 | 144.0 | 36.0 | 0.249 | 6.57 | 122.6 | 44.06 |
| rush-hour | fixed_time | 39,234.0 | 215.2 | 144.8 | 1.362 | 3.48 | 200.1 | 124.15 |
| rush-hour | adaptive | 21,697.4 | 260.6 | 99.4 | 0.753 | 5.28 | 143.6 | 98.61 |
| rush-hour | dqn | 34,378.8 | 211.6 | 148.4 | 1.194 | 3.66 | 183.1 | 120.33 |
| rush-hour | marl | 21,695.4 | 256.8 | 103.2 | 0.753 | 5.17 | 145.5 | 100.64 |

### Paired differences in waiting

Negative values favor MARL. SD is the sample standard deviation of within-seed differences. Percentages use the baseline mean as denominator.

| Traffic | Baseline | MARL minus baseline (vehicle-s) | SD (vehicle-s) | Change |
|---|---|---:|---:|---:|
| low | fixed_time | -4,344.4 | 399.1 | -76.59% |
| low | adaptive | +64.2 | 53.2 | +5.08% |
| low | dqn | -82.4 | 158.9 | -5.84% |
| normal | fixed_time | -10,356.8 | 967.9 | -59.09% |
| normal | adaptive | +311.8 | 820.6 | +4.55% |
| normal | dqn | -2,290.2 | 345.4 | -24.21% |
| rush-hour | fixed_time | -17,538.6 | 1,715.1 | -44.70% |
| rush-hour | adaptive | -2.0 | 1,649.0 | -0.01% |
| rush-hour | dqn | -12,683.4 | 2,381.8 | -36.89% |

### Waiting by seed (vehicle-seconds)

| Traffic | Seed | Fixed | Adaptive | DQN | MARL |
|---|---:|---:|---:|---:|---:|
| low | 11 | 5,106 | 1,279 | 1,575 | 1,294 |
| low | 23 | 5,574 | 1,090 | 1,166 | 1,203 |
| low | 42 | 6,359 | 1,471 | 1,388 | 1,472 |
| low | 67 | 5,777 | 1,201 | 1,496 | 1,281 |
| low | 89 | 5,546 | 1,278 | 1,427 | 1,390 |
| normal | 11 | 18,391 | 6,101 | 9,496 | 7,548 |
| normal | 23 | 16,869 | 6,468 | 8,729 | 6,302 |
| normal | 42 | 16,698 | 7,147 | 10,137 | 8,046 |
| normal | 67 | 17,216 | 6,674 | 9,018 | 6,194 |
| normal | 89 | 18,458 | 7,899 | 9,919 | 7,758 |
| rush-hour | 11 | 41,531 | 23,237 | 38,688 | 22,957 |
| rush-hour | 23 | 38,215 | 21,768 | 33,829 | 20,038 |
| rush-hour | 42 | 39,106 | 22,587 | 34,159 | 21,240 |
| rush-hour | 67 | 39,845 | 20,053 | 32,887 | 21,285 |
| rush-hour | 89 | 37,473 | 20,842 | 32,331 | 22,957 |

## Verification and limits

All 15 groups had byte-identical networks, routes, YAML and manifests. All 45 baseline time-series files matched Day 3 byte for byte. The audit checked all 8,392 completed durations against SUMO trip records and verified the checkpoint copies. No vehicle teleported. One fixed-time rush-hour vehicle had yet to depart. Waiting excludes delay before insertion.

Across 3,000 joint evaluation decisions, 2,815 had more than one rule selected across the grid. Rule counts were 3,430 for action 0, 15,882 for action 1 and 7,688 for action 2. These counts measure decisions, not phase changes. The architecture enforces minimum and maximum green and clearance independently of the learned action.

These results cover one grid and one training run per learned policy. Different subsets of vehicles finished by the horizon. The experiment cannot separate communication benefits from changes to reward and local control. To assess that effect, repeat training with multiple initialization seeds and with neighbor messages disabled while keeping the remaining setup fixed.

## Reproduction

Follow the [training and evaluation instructions](../README.md#train-cooperative-agents-and-compare-all-four-controllers). Local checkpoints and output folders are excluded from Git. The measured files were

- DQN at `outputs/train_20261229T100501.787446Z/dqn.npz`, SHA-256 `44dabfdc44dbd4919477a31ebfe8a1e73eb92dbd30269b3305daa84c966ec8a9`
- MARL at `outputs/marl_20261230T095440.025850Z/marl.npz`, SHA-256 `04bf55698ce5eae3d769bc015c2a9d33a189b866d2cd90493a402b5b0efc69d0`
- Benchmark at `outputs/benchmark_20261230T095545.166037Z` with runs.csv and marl_vs_baselines.json
