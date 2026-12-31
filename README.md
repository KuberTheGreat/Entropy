# ENTROPY · v0.1.0

**Intelligence amidst chaos.**

Decentralized Multi-Agent Reinforcement Learning for Autonomous Urban Mobility.

How much can intersections accomplish with local information and limited communication? ENTROPY compares fixed-time, vehicle-actuated, centralized DQN and cooperative multi-agent control on identical traffic. The current release runs real microscopic traffic in Eclipse SUMO on CPU. On the reference grid, nine agents exchange local traffic information and select a rule independently every three seconds. See the [Day 4 benchmark](docs/DAY4.md) and [Day 6 browser verification](docs/DAY6.md).

Choose **Berkeley · OSM** to run on [OpenStreetMap roads](data/README.md) with synthetic traffic. Press **F** for large maps or click the car icon to enlarge vehicles without zooming. See the [60-run comparison and uncertainty estimates](docs/DAY9.md).

Choose **Cooperative MARL → Chaos mode → Message loss** to interrupt communications. Select a junction to inspect its scores, delivered messages and fallback rule. See the [Day 8 benchmark and inspector guide](docs/DAY8.md).

On the research grid, open **Chaos mode** to dispatch an ambulance, close a road, slow traffic or inject a demand surge in both simulations. See the [Day 7 guide and matched priority trials](docs/DAY7.md).

![ENTROPY Vision comparing fixed-time and cooperative control at 600 seconds](docs/vision.png)

```mermaid
flowchart LR
  YAML[Experiment YAML] --> CLI
  CLI --> Grid[netgenerate + sumolib]
  Grid --> Routes[Seeded boundary routes]
  Routes --> SUMO
  Grid --> SUMO
  Fixed[Fixed-time, adaptive, DQN or MARL] --> Core[Core environment]
  Core <-->|TraCI| SUMO
  Core <-->|HTTP controls and WebSocket snapshots| API[Local simulation API]
  API <-->|Paired steps| Vision[Vision browser dashboard]
  Core --> Pulse[Pulse metrics]
  Pulse --> Files[CSV, JSON, PNG]
```

## macOS quick start

From the repository root, use Python 3.11 and Eclipse SUMO 1.29.0 built for your Mac. If missing, install Python with `brew install python@3.11` using Homebrew. For SUMO, download the matching macOS installer from [Eclipse SUMO releases](https://sumo.dlr.de/releases/1.29.0/), open the package and follow Installer. System installations require the machine owner's approval. The standard EclipseSUMO framework is detected automatically. With a custom install, add its bin directory to PATH and point SUMO_HOME at its share/sumo directory. Check that `sumo`, `netgenerate` and `netconvert` come from the same release. The Python clients alone cannot run traffic.

```bash
./scripts/setup.sh
source .venv/bin/activate
./scripts/smoke_test.sh
python -m entropy generate --config configs/default.yaml
python -m entropy simulate --config configs/default.yaml --scenario normal --seed 42
python -m pytest -q -ra
```

Setup reuses or creates .venv, installs pinned direct dependencies, checks them and generates the three demand files. TraCI requires local TCP access. A few connection retries during startup are normal. Headless runs need no display. For graphics, install and launch [XQuartz](https://www.xquartz.org/) if necessary, then run

```bash
open -a XQuartz
python -m entropy simulate --config configs/default.yaml --scenario normal --seed 42 --gui
```

## Launch ENTROPY Vision

After setup, run `./scripts/vision.sh` from the project root and open [Vision](http://127.0.0.1:8765/). The script finds the newest completed DQN and MARL checkpoints under outputs by timestamp. A fresh clone supports fixed-time and adaptive control immediately after setup. [Train the learned controllers](#train-cooperative-agents-and-compare-all-four-controllers) and restart the server to enable them. No JavaScript build or external map service is required.

1. Choose controllers A and B, traffic demand and a seed. **Run simulation** creates a matched pair of SUMO runs.
2. Pause, advance one step, or adjust the requested speed. Drag or zoom either map to move both. Switch between isometric and overhead views, or expand one panel. Select any signalized junction to compare its approaches and queues.
3. Open **Analytics** for trends and B minus A differences. **Export** downloads a paired CSV through the latest displayed step. The final state stays visible. Reset ends the comparison and unlocks the settings.

The nine-junction layout comes from SUMO. Buildings and vegetation are illustrative. Road widths, vehicle sizes and lateral offsets are exaggerated for clarity. The browser uses the same loopback server as the API. Use Ctrl+C to stop it. See [Vision controls, results and limitations](docs/DAY6.md).

## Real-time simulation API

Start a local service with `python -m entropy serve`. To enable all four controllers, set DQN and MARL to trained checkpoint paths as described [below](#train-cooperative-agents-and-compare-all-four-controllers), then run

```bash
python -m entropy serve --dqn-model "$DQN" --marl-model "$MARL"
```

Check availability with `curl -fsS http://127.0.0.1:8765/api/v1/health`. The backend accepts up to four headless sessions. HTTP handles experiment creation, replay and playback controls. WebSockets stream live vehicles, signals, lane queues, decisions and metrics. See the [API contract](docs/API.md) and [Day 5 verification](docs/DAY5.md). The service is local and unauthenticated.

## Watch traffic in native SUMO-GUI

Run `./scripts/demo.sh` for a three-minute simulated rush hour with adaptive signals. This launches XQuartz on macOS when needed. The 1100 × 740 window centers the nine junctions, renders lanes at 4.8× width without altering simulation geometry and enlarges orange vehicles against a dark background. Scroll to zoom out for the ends of the boundary roads. Vehicle size is exaggerated for visibility, so apparent bumper spacing is schematic.

The demo advances 0.1 simulated seconds per frame at a requested 30 ms delay. Use `./scripts/demo.sh --delay-ms 60` for slower playback. Standard GUI runs default to 200 ms per step. SUMO's toolbar also controls speed and pause. At the horizon the plots and summary are saved and the final view stays open. Press Enter in the launching terminal or close SUMO to finish. Native trip XML finalizes on shutdown. Add `--auto-close` for automated GUI runs. Headless runs always exit automatically.

## Compare and replay

```bash
python -m entropy simulate --controller adaptive --scenario normal --seed 42
python -m entropy benchmark --seeds 11 23 42 67 89
python -m entropy benchmark --scenario normal --seeds 11 42
```

Each benchmark writes outputs/benchmark_<timestamp> with runs.csv, paired.json and a folder per scenario and seed. Each pair shares one saved input set. Select a benchmark directory from the completion log and use it in place of BENCHMARK_DIR below.

```bash
python -m entropy replay BENCHMARK_DIR/normal/42/adaptive --gui
python -m entropy replay BENCHMARK_DIR/normal/42/inputs --controller fixed_time
```

Replay also accepts a standalone simulation directory. It defaults to the recorded policy or fixed time for inputs alone. The seed, time step, network, demand and horizon come from the original files. Use trusted local folders. Checksums detect accidental edits to inputs. Day 1 runs have no original checksums and are imported with a warning. Keep the original folder for comparison. See [Day 2 results](docs/DAY2.md) for measurements and assumptions.

## Train cooperative agents and compare all four controllers

Use the activated environment from setup. Train both models on the same 30 traffic seeds. If you already have the Day 3 DQN, reuse its checkpoint. Each training command logs its output folder. Set DQN and MARL to the corresponding checkpoints.

```bash
python -m entropy train --controller dqn --episodes 30 --training-seed 1001
python -m entropy train --controller marl --episodes 30 --training-seed 1001
DQN=outputs/train_TIMESTAMP/dqn.npz
MARL=outputs/marl_TIMESTAMP/marl.npz
./scripts/demo.sh --controller marl --model "$MARL"
python -m entropy benchmark --model "$DQN" --marl-model "$MARL" --seeds 11 23 42 67 89
```

Replace TIMESTAMP with each run's actual timestamp. The benchmark creates 60 runs. Each group of four controllers replays the same saved files. Set ROOT to the logged benchmark folder to audit the comparison and replay a trained agent team.

```bash
ROOT=outputs/benchmark_TIMESTAMP
python scripts/audit_benchmark.py "$ROOT"
python -m entropy replay "$ROOT/normal/42/marl" --gui
```

The audit verifies input equality, model copies and native trip durations. Each MARL run saves per-intersection rule choices in actions.json. The benchmark writes paired differences and their sample standard deviations to marl_vs_baselines.json. Checkpoints and simulation outputs stay local. The [architecture](docs/ARCHITECTURE.md) describes the agent observations, message exchange and training objective.

## Train and evaluate one DQN

Run the commands from the repository root with .venv active. The first command prints the training directory. Set MODEL to its dqn.npz file. A short smoke configuration is useful for integration checks. Use the default 600-second horizon for the Day 3 comparison.

```bash
python -m entropy train --config configs/default.yaml --episodes 30 --training-seed 1001
MODEL=outputs/train_20261229T100501.787446Z/dqn.npz  # replace after retraining
python -m entropy simulate --controller dqn --model "$MODEL" --scenario normal --seed 42
./scripts/demo.sh --controller dqn --model "$MODEL"
python -m entropy benchmark --model "$MODEL" --seeds 11 23 42 67 89
```

Supplying a model includes both conventional controllers and rejects overlapping training seeds. The benchmark saves paired.json for adaptive versus fixed time and dqn_vs_baselines.json for DQN minus each baseline. To verify a completed benchmark and inspect the checkpoint in the GUI, substitute its actual output path below.

```bash
python scripts/audit_benchmark.py BENCHMARK_DIR
python -m entropy replay BENCHMARK_DIR/normal/42/dqn --gui
```

Replay automatically uses the stored checkpoint and checks its digest. Training outputs are ignored by Git. Preserve the training folder and benchmark directory to retain the exact model and inputs. The smooth demo is a different time step and horizon. See [Day 3 results](docs/DAY3.md) for the matched evaluation.

## Experiment inputs

Edit [default.yaml](configs/default.yaml) or pass a copy. The 3×3 network has nine signals, 12 boundary terminals and 48 directed road edges. Junctions are 200 m apart. Each approach receives 15 s green, 4 s yellow and 2 s all-red in an 84 s cycle. The timing guard requires at least 3 s yellow and rounds speed divided by 3.5 m/s² upward. These are simulation assumptions only.

Choose `low`, `normal` or `rush-hour` for 360, 1080 or 2160 scheduled vehicles/hour. The generator rounds rate × hours and samples departure slots uniformly with replacement. Actual insertion can be delayed. The seed controls demand and SUMO. Use steps of at most one second dividing one second exactly in integer milliseconds. The smoke configuration runs 120 simulated seconds.

Generate refreshes scenarios/grid_3x3. Simulate builds a private copy in outputs/<UTC timestamp>_<scenario>_<seed>_<controller> and saves config.yaml, run.yaml, grid.net.xml, demand.rou.xml, sumo.log and trips.xml. Preserve these ignored directories separately for research. Compare the network and route files byte for byte before comparing controllers.

## Reading Pulse

Each timeseries.csv row describes the end of a step. The file `summary.json` covers the fixed horizon. The plots are volume.png, queue.png and waiting.png.

| Measure | Meaning |
|---|---|
| time_s, active | Simulation seconds and current vehicles with valid speed samples |
| departed, arrived | Events during the step in CSV and totals in JSON |
| mean_speed_mps | Arithmetic mean in m/s, weighted by vehicle samples across the run. Missing when empty |
| mean_queue_vehicles | Halted vehicles per non-internal lane, including empty lanes, averaged over steps in JSON |
| halted, peak_halted | Vehicles below 0.1 m/s anywhere, including internal junctions, and maximum simultaneous count |
| waiting_vehicle_s | Cumulative halted count × step seconds, including unfinished traffic. Excludes pre-insertion delay |
| co2_mg | Cumulative modeled vehicle CO₂ rates in mg/s integrated over steps. Negative invalid rates contribute zero |
| teleport_starts, teleported_vehicles | Step events and unique affected IDs respectively |
| mean_completed_trip_s | Mean arrival minus actual departure for finishers only. Individual seconds in completed_trips_s.json. Empty mean is null |
| incomplete | Planned minus arrived, split into not_departed and in_flight. unfinished_elapsed_vehicle_s sums observed time since insertion for unfinished vehicles |

**Limitations.** The horizon does not drain the network. Slow trips can be censored, so read travel times alongside completion counts and waiting. Demand is synthetic, routes use shortest paths, the fixed-time signals are synchronized and CO₂ is model-based. The adaptive policy is a local heuristic. The DQN selects one shared rule for all intersections. Real-city calibration remains future work.

See [architecture](docs/ARCHITECTURE.md), [roadmap](docs/ROADMAP.md) and [progress](docs/PROGRESS.md).
