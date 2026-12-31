# Day 9 · Berkeley transfer experiment

Run `./scripts/vision.sh` and open [Berkeley in Vision](http://127.0.0.1:8765/?network=berkeley). Choose a pair and start. **F** toggles large maps with playback controls. Expand a panel to follow one controller. **Esc** restores the dashboard. Click the car icon beside 2D/3D for 1×, 1.5× or 2× symbols on both maps. Vehicle scaling is independent of zoom. Larger symbols can overlap in queues, especially on narrow OSM lanes. Raw positions and metrics are unchanged.

![Live comparison in downtown Berkeley at 1.5× vehicle size](berkeley.png)

Map data [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0. See [source and filtering](../data/README.md). This is a simulation on a filtered street network. Traffic demand and signal timings are synthetic. The metrics do not describe observed Berkeley traffic.

## Experimental design

Can grid-trained policies transfer to an irregular network without retraining? We reused the Day 3 DQN and Day 4 cooperative checkpoint, with exploration off. SUMO 1.29.0 converted the pinned road subset into 64 directed edges, 95 external lanes and eight signal controllers. Five tagged endpoints controlled no links and SUMO omitted their signal programs. Conversion joins nearby junctions at an 18 m threshold. The surviving programs serve one incoming road at a time, with 15 s fixed green, 4 s yellow and 2 s all-red. Other controllers use 6–25 s green bounds. This simplifies actual intersection layouts. Two controllers have no directly adjacent downstream signal and therefore use the Day 8 local fallback throughout MARL runs. Six can use the learned policy. The experiment evaluates that combination.

For each demand level, five held-out traffic seeds (11, 23, 42, 67, 89) ran under all four policies. The seeds have been used in previous evaluations. Each run starts empty and stops at 600 s, with one-second steps, no drain and no interventions. Seeded departures sample reachable boundary-to-boundary shortest paths crossing at least one signal. Rates of 360, 1080 and 2160 vehicles/hour yield 60, 180 and 360 planned trips. All vehicles departed. There were zero teleports in 60 runs. The audit checked the same network, configuration and route bytes for each four-way comparison, training seed separation, checkpoint hashes and **9,460** completed durations against SUMO tripinfo.

## Results

Equal-weight means over five seeds. Wait includes observed halted vehicle-seconds for unfinished vehicles. Queue is halted vehicles per external lane. Trip duration averages finishers only. CO₂ is the modeled total over the observed horizon. Comparing emissions alone can reward low throughput.

| Demand | Controller | Wait (vehicle-s) | Queue | Arrived | Incomplete | Trip (s) | CO₂ (kg) |
|---|---|---:|---:|---:|---:|---:|---:|
| Low | Fixed | 2,907.0 | 0.051 | 49.0 | 11.0 | 115.3 | 11.99 |
| Low | Adaptive | 1,454.6 | 0.026 | 52.4 | 7.6 | 89.2 | 9.77 |
| Low | DQN | 1,474.2 | 0.026 | 52.2 | 7.8 | 89.4 | 9.83 |
| Low | MARL | 1,516.4 | 0.027 | 51.6 | 8.4 | 89.9 | 9.90 |
| Normal | Fixed | 10,388.0 | 0.180 | 141.0 | 39.0 | 128.1 | 39.83 |
| Normal | Adaptive | 5,491.0 | 0.096 | 149.2 | 30.8 | 96.4 | 31.82 |
| Normal | DQN | 6,217.8 | 0.109 | 150.8 | 29.2 | 103.3 | 33.67 |
| Normal | MARL | 6,178.0 | 0.108 | 148.2 | 31.8 | 101.1 | 33.51 |
| Rush | Fixed | 27,594.0 | 0.478 | 254.0 | 106.0 | 146.5 | 90.30 |
| Rush | Adaptive | 15,501.6 | 0.266 | 290.6 | 69.4 | 113.5 | 72.52 |
| Rush | DQN | 21,538.6 | 0.376 | 266.4 | 93.6 | 133.3 | 84.08 |
| Rush | MARL | 16,011.8 | 0.276 | 286.6 | 73.4 | 115.9 | 74.60 |

Adaptive had the lowest mean waiting across all three demand levels. DQN completed the most trips under normal demand. Under rush demand MARL cut waiting by 42.0% relative to fixed time and completed 32.6 more trips per run on average.

### Paired uncertainty

Each cell shows the mean difference in waiting (vehicle-s) from fixed time with a nominal 95% paired Student t interval. Negative values favor the row controller.

| Controller | Low | Normal | Rush |
|---|---:|---:|---:|
| Adaptive | −1452 [−1775, −1129] | −4897 [−5804, −3990] | −12092 [−13958, −10227] |
| DQN | −1433 [−1748, −1118] | −4170 [−5194, −3146] | −6055 [−8757, −3354] |
| MARL | −1391 [−1643, −1138] | −4210 [−5285, −3135] | −11582 [−13923, −9241] |

For each contrast, subtract within seed and use mean ± 2.77645 × sample SD / √5. The direct rush-hour MARL minus adaptive estimate was +510 [−1696, +2717]. The data leave either ranking plausible. MARL minus DQN was −5527 [−8075, −2978]. These exploratory intervals assume independent, approximately normal seed differences and have no multiplicity adjustment. Five seeds on one map cannot establish performance across cities. They do not measure training variability, map errors or demand-model uncertainty.

## Reproduction

Use the project Python environment and the [original checkpoint workflow](../README.md#train-cooperative-agents-and-compare-all-four-controllers). Run from the repository root with DQN and MARL pointing to their respective files.

```sh
.venv/bin/python -m entropy benchmark --config configs/berkeley.yaml --model "$DQN" --marl-model "$MARL" --seeds 11 23 42 67 89
.venv/bin/python -m scripts.audit_berkeley "$BENCHMARK_DIR" > outputs/berkeley-audit.json
```

Set BENCHMARK_DIR to the emitted output folder before the second command. The actual run used three concurrent invocations with one --scenario each. The audit also accepts all three directories as positional arguments. Per-seed measurements are in runs.csv. The local run folders under outputs were benchmark_20261231T131722.068182Z (low), benchmark_20261231T131716.564615Z (normal) and benchmark_20261231T131719.491141Z (rush-hour).

| File | SHA-256 |
|---|---|
| berkeley.osm | be1ca8791bd66a0828796f64a2c3996174bef73772de7586ae069b5577e7377e |
| dqn.npz | 44dabfdc44dbd4919477a31ebfe8a1e73eb92dbd30269b3305daa84c966ec8a9 |
| marl.npz | 04bf55698ce5eae3d769bc015c2a9d33a189b866d2cd90493a402b5b0efc69d0 |

## Verification

- `.venv/bin/python -m pytest -q -ra` passed 46 tests in 125.40 s without skips, including Berkeley import, checksum rejection, routing and paired streaming.
- `./scripts/smoke_test.sh` finished 120 s on the reference grid with 36 departures, three arrivals, 33 active and zero teleports.
- Headless Chrome passed scripts/verify_osm.py, verify_loss.py, verify_vision.py and verify_chaos.py. The Berkeley check exercised both projections, synchronized size changes, single-panel expansion, mobile layout and reset. Large maps measured 769 px high at 1440 × 900. The grid regression completed 600 seconds and exported 1,200 CSV rows.
