# Day 8 · When the signals stop talking

Launch `./scripts/vision.sh` with a trained MARL checkpoint and open [Vision](http://127.0.0.1:8765/). Select **Cooperative MARL** on either side. Open **Chaos mode → Message loss**, choose 50% loss or Blackout and a duration, then apply. Click a junction or focus its canvas and press Enter. Pause and step to inspect successive decisions.

![Blackout with all nine agents in local fallback](outage.png)

## Reading the inspector

The first line reports live signals and traffic. The decision below it uses the observation at the displayed decision time, which can be several frames older. The first decision starts with a zero observation. Each agent ranks three release rules every three seconds. Q values estimate future reward under the model. They are neither probabilities nor causal feature attributions.

| Rule | When a protected green can end after its minimum |
|---|---|
| 0 | The served approach is empty |
| 1 | The approach is empty, or competing traffic is waiting and no served vehicle is halted |
| 2 | The approach is empty, or the opposing queue exceeds the served vehicle count |

The highlighted Q score identifies the model proposal. The rule line shows the applied choice. An amber ring means some neighbors were lost. The agent averages only the delivered messages. A red ring means none arrived. Rule 0 takes over using local sensors, even if another Q score wins. In the screenshot, A1 proposed rule 1 and applied rule 0. The signal program preserves green bounds and yellow and all-red clearance. Emergency priority remains a separate adjustment. Clear disruptions also stops the other temporary disruptions. Recovery takes effect at the next decision.

## Paired communication benchmark

From the project root, use a new output directory and the trained Day 4 checkpoint.

```sh
.venv/bin/python -m scripts.benchmark_loss outputs/marl_20261230T095440.025850Z/marl.npz outputs/loss8
```

SUMO 1.29.0 ran 15 normal-demand episodes with 180 planned vehicles each, one-second steps and a 600-second horizon. Each seed reused the verified input bytes of its healthy run. The checkpoint SHA-256 was `04bf55698ce5eae3d769bc015c2a9d33a189b866d2cd90493a402b5b0efc69d0`. No retraining. The intervention ran from 120 s inclusive to 240 s exclusive, covering 40 decisions, 960 directed messages and 360 agent decisions per trial. The benchmark checks complete delivery before and after the outage.

Means across five matched seeds, including all observed waiting through the horizon. Each condition had zero teleports.

| Loss setting | Messages lost | Fallback decisions | Wait (vehicle-s) | Arrived | Incomplete |
|---|---:|---:|---:|---:|---:|
| Healthy | 0 | 0 | 7,169.6 | 144.0 | 36.0 |
| 50% | 481.2 | 62.6 | 7,149.0 | 143.6 | 36.4 |
| Blackout | 960 | 360 | 6,830.2 | 143.4 | 36.6 |

Per-seed values from `loss.csv`. Each pair gives wait in vehicle-seconds and arrivals.

| Seed | Healthy | 50% loss | Blackout | Partial loss count | Partial fallback count |
|---|---:|---:|---:|---:|---:|
| 11 | 7548 / 149 | 7108 / 149 | 6974 / 147 | 477 | 64 |
| 23 | 6302 / 140 | 6633 / 140 | 6208 / 140 | 476 | 58 |
| 42 | 8046 / 141 | 8185 / 139 | 7380 / 148 | 480 | 57 |
| 67 | 6194 / 152 | 6020 / 151 | 6466 / 143 | 452 | 57 |
| 89 | 7758 / 138 | 7799 / 139 | 7123 / 139 | 521 | 77 |

Healthy means match Day 4. During the blackout condition, mean total wait fell 4.7% and arrivals fell by 0.6. Seed 67 lost nine arrivals while seed 42 gained seven. The outage changes which policy executes. These results demonstrate continuity and recovery in this grid, without establishing that communications hurt performance or quantifying the benefit of fallback alone. One loss realization per traffic seed and a fixed outage window limit generalization. Only agent message loss is simulated. Local sensors, controller processes and SUMO remain operational.

## Vehicle rendering and checks

![Zoomed isometric rush-hour traffic at the stop bars](vehicles.png)

Vision anchors vehicles at their front bumpers, maps approaches to the widened stop bars and adjusts symbol spacing and size in queues. The isometric camera shows shaded bodies, roofs and windows. These illustration offsets leave raw SUMO positions and metrics unchanged.

- `.venv/bin/python -m pytest -q -ra` passed 44 tests in 80.82 seconds with no skips. The new integration test checks exact outage boundaries, early clear, rule selection and identical replay actions, event logs and summaries.
- `./scripts/smoke_test.sh` completed 120 seconds with 36 departures, three arrivals, 33 active and zero teleports.
- Headless Chrome passed `scripts/verify_loss.py`, `scripts/verify_vision.py` and `scripts/verify_chaos.py` using the project Python. Checks included 0/24 to 24/24 recovery, three Q scores, mobile controls, a full 600-second comparison, 1,200 CSV rows, emergency dispatch and JSON export. Zoomed rush-hour views were inspected in both projections.
