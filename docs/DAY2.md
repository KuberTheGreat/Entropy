# Day 2 · Adaptive signals versus fixed time

The adaptive controller reduced observed waiting and increased arrivals in **all 15 matched pairs**. At normal demand it averaged 23.2 additional arrivals by 600 seconds and 10,668.6 fewer vehicle-seconds of waiting.

## Protocol

Run `python -m entropy benchmark --config configs/default.yaml --seeds 11 23 42 67 89` with Python 3.11.18 and SUMO 1.29.0. The local evidence directory is `outputs/benchmark_20261229T095233.050198Z`. Its runs.csv contains 30 runs. Each of three demand levels has five paired seeds. Every run started empty and used a 600-second horizon, 1-second steps, no warm-up and no drain.

Both controllers used the same cyclic approach order, 4-second yellow and 2-second all-red intervals. Fixed green was 15 seconds. Adaptive green lasted 6–25 seconds depending on the presence of traffic on the served approach. All 15 pairs had byte-identical network, demand, configuration and manifest files. All recorded completed-trip durations matched SUMO tripinfo. No vehicles teleported.

## Results

Each value is an unweighted mean over five seeds. Reductions use the ratio of mean waiting totals. SD is the sample standard deviation of within-seed differences in waiting.

| Demand | Planned | Arrivals fixed → adaptive | Incomplete fixed → adaptive | Waiting fixed → adaptive (vehicle-s) | Reduction | Paired SD (vehicle-s) |
|---|---:|---:|---:|---:|---:|---:|
| Low | 60 | 41.2 → 49.6 | 18.8 → 10.4 | 5,672.4 → 1,263.8 | 77.72% | 394.2 |
| Normal | 180 | 120.0 → 143.2 | 60.0 → 36.8 | 17,526.4 → 6,857.8 | 60.87% | 997.2 |
| Rush hour | 360 | 215.2 → 260.6 | 144.8 → 99.4 | 39,234.0 → 21,697.4 | 44.70% | 1,475.1 |

| Demand | Queue per lane | Speed (m/s) | Completed trips only (s) | Modeled CO₂ (kg) |
|---|---:|---:|---:|---:|
| Low | 0.197 → 0.044 | 4.22 → 8.37 | 185.5 → 96.2 | 18.80 → 12.01 |
| Normal | 0.609 → 0.238 | 4.04 → 6.80 | 190.0 → 117.0 | 58.73 → 42.04 |
| Rush hour | 1.362 → 0.753 | 3.48 → 5.28 | 200.1 → 143.6 | 124.15 → 98.61 |

Each arrow reads fixed time to adaptive. One fixed rush-hour vehicle had yet to enter at cutoff across all five seeds. Waiting excludes pre-insertion delay. Incomplete counts include it. Completion times cover different subsets, and emissions and waiting stop at the cutoff. These results describe observed performance on one synthetic grid against a single synchronized schedule. Five seeds do not establish generalization. A tuned fixed-time baseline, held-out patterns and a separate drain experiment would help isolate the effect of actuation.

## Seed-level observations

| Demand | Seed | Arrivals fixed → adaptive | Waiting fixed → adaptive (vehicle-s) |
|---|---:|---:|---:|
| low | 11 | 41 → 49 | 5,106 → 1,279 |
| low | 23 | 38 → 48 | 5,574 → 1,090 |
| low | 42 | 49 → 54 | 6,359 → 1,471 |
| low | 67 | 40 → 51 | 5,777 → 1,201 |
| low | 89 | 38 → 46 | 5,546 → 1,278 |
| normal | 11 | 127 → 148 | 18,391 → 6,101 |
| normal | 23 | 117 → 136 | 16,869 → 6,468 |
| normal | 42 | 119 → 148 | 16,698 → 7,147 |
| normal | 67 | 126 → 145 | 17,216 → 6,674 |
| normal | 89 | 111 → 139 | 18,458 → 7,899 |
| rush-hour | 11 | 214 → 263 | 41,531 → 23,237 |
| rush-hour | 23 | 213 → 252 | 38,215 → 21,768 |
| rush-hour | 42 | 218 → 263 | 39,106 → 22,587 |
| rush-hour | 67 | 210 → 260 | 39,845 → 20,053 |
| rush-hour | 89 | 221 → 265 | 37,473 → 20,842 |
