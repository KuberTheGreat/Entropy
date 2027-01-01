# Day 1 · v0.1.0

Completed on an M1 MacBook Air with 8 GiB RAM, macOS 27.0.1, Python 3.11.18 and SUMO, TraCI and sumolib 1.29.0. The existing .venv passed pip check. The installed framework was outside PATH and SUMO_HOME was unset. Project-local discovery resolved both. Local TCP permission was needed for TraCI. XQuartz supplied display :0.

- Generated nine controlled intersections, verified protected transitions and vehicle movement, and preserved three seeded demand levels.
- Validated the context-managed simulation, fixed-time controller, CLI, metrics, native trip records and plots. All 11 tests passed in 8.14 s with no skips.
- Headless and GUI smoke runs each advanced 120 s with 36 departures, 3 arrivals and zero teleports.
- Normal seed 42 at 600 s produced 180 departures, 119 arrivals, 61 in flight and zero teleports. All 119 completed durations matched SUMO tripinfo. Repeated runs produced byte-identical network, routes, CSV, summary, trip JSON and plots after stabilizing floating-point aggregation.
- Local reference run is outputs/20261229T093754.365267Z_normal_42_fixed_time. Generated artifacts are ignored by Git. A folder without summary.json may be an interrupted attempt.

No open Day 1 blockers. Intel hardware remains untested. The 600 s cutoff censors 61 trips, so the observed completed-trip mean cannot represent all demand. No policy comparison has been performed.

Day 1 recommendation was to prioritize immutable scenario replay, a paired multi-seed benchmark with a declared drain or censoring rule, and a safety-tested adaptive baseline. Learning and frontend work remain deferred.

# Day 2 · Adaptive control and replay

Completed local vehicle-actuated control, checked replay, paired benchmark reporting and interactive SUMO viewing. The GUI now holds after export and supports an explicit auto-close option. The demo uses 0.1-second simulation steps and enlarged vehicles. The GUI replay of normal seed 42 remained open until Enter and matched the headless adaptive CSV byte for byte. Legacy replay of the Day 1 reference also matched the original CSV.

All 22 tests passed in 20.56 seconds with no skips. The headless smoke script and an accelerated GUI demo completed. Real SUMO phase tests covered two lanes at 1 s and 0.5 s steps, both green bounds and unchanged clearance. All 30 default benchmark runs completed. See [Day 2 results](DAY2.md) for per-seed results, limitations and exact reproduction command.

No Day 2 blockers. The experiment uses one synthetic grid and no drain. Future validation should include held-out demand, a tuned conventional reference and a drain sensitivity check. Stopped before reinforcement learning.

# Day 3 · Single-agent DQN

Trained one centralized controller on 30 SUMO episodes and benchmarked it in 45 matched runs across three policies. See [Day 3](DAY3.md) for actual results and limitations. Adaptive remains the strongest baseline. Normal seed 42 replay matched the original DQN actions, CSV and summary byte for byte. The audit checked every input triple and all 6,144 completed durations.

All 27 tests passed in 40.26 seconds with no skips. Headless smoke and accelerated GUI demo passed. The GUI uses 4.8× rendered lane width instead of 2×. A live SUMO screenshot verified all nine intersections at the original zoom. Simulation geometry remains unchanged.

No execution blockers. Keep the trained model in its ignored output folder. Future single-agent evaluation needs independent training repetitions and additional demand patterns. Stopped before multi-agent reinforcement learning.

# Day 4 · Cooperative multi-agent control

Trained a parameter-sharing team of nine signal agents for 30 episodes and evaluated all four controllers on 15 identical traffic inputs. [Day 4 results](DAY4.md) include per-seed waiting, paired differences and limitations. Cooperative control reduced mean waiting relative to centralized DQN in every demand level. Its rush-hour waiting was effectively tied with adaptive.

All 31 tests passed in 35.01 seconds with no skips. The smoke script and accelerated cooperative GUI demo passed. Normal seed 42 replay matched the original MARL actions, summary and time series byte for byte. The audit covered 60 runs and 8,392 completed trips.

No open execution blockers. Further research needs multiple training repetitions and a controlled communication ablation. Stopped before backend development.

# Day 5 · Backend and real-time API

Implemented the loopback HTTP and WebSocket service for all four controllers and extracted the shared episode engine. The [API contract](API.md) covers sessions, playback, replay, network geometry and snapshots. The [verification report](DAY5.md) records 2,400 advancing frames and 26 matching reference files from four concurrent sessions. All 36 tests and the smoke script passed.

The test server was shut down. The service is local, unauthenticated and limited to four active sessions. Checkpoints and output directories remain outside Git. No open Day 5 blockers. Stopped before frontend development.

# Day 6 · ENTROPY Vision

Implemented a browser dashboard with linked isometric and overhead maps, matched two-controller playback, junction inspection, analytics and paired CSV export. The [Day 6 report](DAY6.md) records 39 passing tests, the headless smoke test, desktop and mobile browser verification, 1,200 exported rows and 13 reference files matching Day 4.

The renderer is designed for the generated grid. Decorative scenery and enlarged vehicle symbols are illustrative. The final frame persists until reset or another run. Stopped before chaos mode.

# Day 7 · Chaos mode and green corridors

Added paired SUMO disruptions, checked replay, ambulance priority and interactive Vision overlays. [Day 7 results](DAY7.md) cover 43 passing tests, a 120-second smoke run, two Chrome checks and eight matched runs with zero teleports. Ambulance travel fell for three controllers and stayed unchanged for DQN on the tested route. The live wait counter included one extra stationary sample compared with SUMO. Stopped before fault tolerance and agent explainability.

# Day 8 · Communication loss and agent decisions

Implemented deterministic link loss, local fallback, automatic recovery and a per-junction decision inspector. Updated car depth and stop-bar alignment in both views. [Day 8](DAY8.md) documents 15 matched runs, 44 passing tests, smoke and three Chrome checks. Mean arrivals fell from 144 to 143.4 under a 120-second blackout despite lower mean wait. No teleports. Stopped before Day 9.

# Day 9 · OpenStreetMap and controlled experiments

Shipped a pinned Berkeley road subset, matched four-way experiments, paired uncertainty audit and larger Vision maps with car sizing. [Day 9](DAY9.md) covers 60 runs, 9,460 checked native durations, zero teleports, 46 passing tests, smoke and four Chrome suites. Adaptive had the lowest mean wait. The rush-hour MARL versus adaptive interval crossed zero. Berkeley uses simulated traffic, with local fallback at two of eight signals. Stopped before Day 10.

# Day 10 · Release and portfolio

Prepared ENTROPY 1.0 for private Docker Compose deployment and separate static portfolio hosting. [Release verification](DAY10.md) covers 47 passing tests, the smoke run, browser checks, eight repeated emergency trials and identical native and container summaries across four controllers. The [deployment guide](DEPLOYMENT.md) includes checkpoint mounts, persistence, backup, rollback and optional manual Pages publishing.
