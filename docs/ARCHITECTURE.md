# Architecture

```mermaid
flowchart LR
  Config[Validated YAML] --> Grid[Generated grid or OSM import]
  Grid --> Demand[Seeded traffic]
  Demand --> Inputs[Sealed inputs]
  Inputs --> Episode
  Policy[Fixed, adaptive, DQN or MARL] --> Episode
  Episode <-->|TraCI| SUMO
  Vision[Browser] <-->|WebSocket| API[Local aiohttp server]
  API --> Episode
  CLI --> Episode
  Episode --> Pulse[Traffic metrics]
  Pulse --> Exports[CSV, JSON and plots]
```

The CLI validates the entire YAML document before starting a process. A UTC directory isolates each run. Generation and simulation share the same builders, so a stale scenario file cannot silently affect a run. Replay requires matching configuration, seed and software versions.

**Core.** netgenerate attaches a road at each boundary approach and disables U-turns. sumolib checks the signal count and provides directed passenger paths between distinct terminals. The builder removes the timestamped XML header for repeatability. It verifies the incoming road behind each green and checks each yellow and clearance against the configured duration. One approach at a time sacrifices capacity but avoids opposing turn conflicts. SUMO owns the static clock. FixedTime selects program 0 once and never resets a running phase.

**Episode ownership.** A context manager starts one SUMO process on a free local port, holds its own TraCI connection and waits for exit even on exceptions. Each step calls the controller before advancing SUMO, then collects subscriptions. Observations include IDs, positions in network meters, speeds, consecutive waiting seconds, lane counts, queues and signal strings. Future Gymnasium or PettingZoo adapters can map observations to tensors and supply actions through a controller. They should retain native protected transitions. The fixed horizon permits direct comparison even when all vehicles finish early.

**Pulse.** A collector retains step aggregates and per-vehicle departure times. TraCI reports events after a step, so timestamps are shifted back by one step for insertion and arrival. Integrating stopped samples avoids adding repeated consecutive waiting counters. Sorted subscriptions and accurate floating-point summation stabilize exports. The collector keeps rows in memory, which limits very long, high-frequency experiments. A display-independent Matplotlib Figure writes PNG files after SUMO exits.

**Scope.** Framework discovery accommodates standard macOS installations without editing shell startup files. The small framework path fallback is platform-specific. Output folders and scenario XML are generated locally. The simulation engine runs without a database or a separate API service.

## Day 2

Adaptive reads the previous step's lane counts and signal subscriptions at each junction. On the first observed interval of a green it sets remaining time to the maximum minus the elapsed interval. After the minimum, an empty served approach expires the green. A moving vehicle anywhere on the incoming road counts as demand. The controller never replaces a phase state. SUMO enforces cyclic service, yellow and all-red even when all lanes are empty. Defaults bound green to 6–25 seconds.

The experiment runner separates scenario generation from execution. A fresh scenario stores SHA-256 digests of the network, demand and YAML plus the SUMO release string. Replay checks these before copying the bytes to a new folder. These are integrity checks, not authentication or filesystem locks. Older Day 1 runs can only be checked against their saved metadata. No original file is overwritten. Keep the same software and controller implementation for exact replication.

Each benchmark trial generates inputs once. Both policies restore them independently into separate child folders. Sequential execution limits peak memory. The runner writes one CSV row per run and a final JSON summary with pair counts, means, adaptive minus fixed differences and sample standard deviations of paired differences. Undefined values are excluded in pairs. A missing paired.json indicates an incomplete benchmark.

GUI pacing changes wall time only. The demo preset separately reduces the simulation step and changes the horizon, so its results must stay separate from the default trials. Holding the connection after metrics export lets the viewer inspect the last frame without advancing the simulator.

## Day 3 · ENTROPY Neural

A single network chooses one rule for the entire grid every three seconds. There is one state vector, one action, one reward and one replay buffer. Each junction applies that rule to local counts. All phases retain their original cyclic order and SUMO transitions. An empty green is released after the six-second minimum. The upper bound is 25 seconds. A nonempty approach follows the chosen action.

| ID | Rule after the minimum |
|---|---|
| 0 | Hold while occupied, as in the adaptive policy |
| 1 | Release if another approach has a queue and no served vehicle is halted |
| 2 | Release if the number halted elsewhere at this junction exceeds the number on the served approach |

The state averages eight values across junctions. They are total incoming vehicles divided by 10, served vehicles divided by 5, halted served vehicles divided by 5, opposing queue divided by 10, green age divided by its maximum, and indicators for minimum green reached, simultaneous served demand and opposing queue, and green active. The initial state is zero. Averaging discards spatial distinctions, which limits what this controller can learn.

The NumPy network uses 8 inputs, 32 and 16 ReLU units and 3 linear Q values. An interval earns one point per arrival and loses one point per 30 halted vehicle-seconds on non-internal lanes. Pulse additionally counts halted vehicles on junction internals. Uniform replay holds up to 10,000 transitions. After collecting 64 transitions the trainer samples 64 without replacement per update. Targets are reward plus 0.95 times the highest frozen next-state Q value, with zero bootstrap at the horizon. Huber loss and Adam at 0.001 update the online weights. The target copies them every 200 updates. Epsilon starts at 1 and decays linearly to a 0.05 floor by 80% of training.

Evaluation uses greedy argmax without learning. Each DQN run saves action timestamps in actions.json, the inference checkpoint and a SHA-256 digest in run.yaml. The checkpoint includes the training seeds and final network weights. Optimizer state and buffer are not included, so it supports inference rather than exact training continuation. No additional deep learning framework or GPU is needed.

## Day 4 · Cooperative control

The cooperative policy uses parameter-sharing independent Q-learning. Each signal has its own observation, action and reward. A single 10 → 32 → 16 → 3 network evaluates the nine local observations in a batch. No global traffic state enters the greedy decision. Each agent chooses among the same three bounded release rules as the centralized DQN. All timing guards and native SUMO transitions remain active.

**ENTROPY Mesh.** At reset the controller maps each incoming lane to its owning signal. The destination of a controlled link identifies a downstream neighbor when its outgoing lane feeds another signal. Deduplicating links removes extra turns and lanes, and boundary exits have no neighbor. The default bidirectional grid has four corners of degree two, four edge signals of degree three and one center of degree four. Each decision uses the eight local features defined above plus the mean incoming vehicle count and mean total queue reported by adjacent signals, each divided by ten. The first observation is zero. Subsequent messages use the same simulation snapshot and travel exactly one hop. Communication is synchronous and defaults to lossless delivery. See Day 8 for outage injection.

**Learning.** Every three seconds each agent receives the team arrival count divided by the number of agents, minus (0.7 × local halted vehicle-seconds + 0.3 × mean neighboring halted vehicle-seconds) / 10. Queues include incoming non-internal lanes. Only the reward uses the global arrival count. Exploration is independent per signal. A joint step appends one transition per signal to the common 10,000-entry replay buffer and takes one optimizer step after warm-up. The other optimizer and target settings follow Day 3. Format 2 checkpoints store shared weights and training seeds, while format 1 remains reserved for the centralized DQN.

**Interpretation.** This design changes observation scope, decision granularity and reward together. Comparing it with the centralized DQN does not isolate the effect of messages. A controlled communication ablation with multiple independent training seeds would address that question.

## Day 5 · Local simulation service

The CLI and API use the same Episode implementation for scenario preparation, model loading, observations, decision cadence and Pulse exports. Each session owns one Environment, SUMO process, TraCI connection and collector. The server binds to loopback. Operators choose configuration and model paths at startup, and clients reference existing sessions by opaque IDs. Replay uses the verified local inputs and starts at zero.

The aiohttp event loop handles REST requests, snapshots and WebSockets. Blocking SUMO work runs in worker threads. Session locks serialize commands and steps, so pause acknowledgement is a boundary between simulation intervals. One server-wide lock serializes port selection and startup. Another serializes plotting to protect Matplotlib's shared state. Neither is held for continuous simulation stepping.

A playback task targets step length divided by speed in wall seconds, subtracting computation time. It advances one SUMO interval at a time even under load. A slow subscriber sees the most recent complete snapshot and can detect skipped updates using sequence numbers. Each listener holds one notification flag, so pending network writes cannot build an unbounded queue of historical frames. The complete time series remains available on disk.

Sessions start paused. They terminate through the configured horizon, explicit stop, failure or server shutdown. Cleanup closes TraCI and waits for SUMO before exporting nonempty data. Terminal state is published after finalization. Session metadata and frames are retained in a bounded in-memory registry. There is no persistence of active processes. See the [API contract](API.md) for limits and status semantics.

## Day 6 · Vision

The existing aiohttp service serves a small allowlist of packaged HTML, CSS, SVG and JavaScript assets. The browser needs no framework, tile requests or build pipeline. A cached preview is generated with the configured netgenerate settings. The two real episodes start only on Run or Step.

The comparison WebSocket owns both sessions and reuses Day 5's registry, export lock and per-session step locks. The second session replays the first session's sealed inputs. Each credit advances both simulations concurrently and returns a matched frame only when their clocks agree. This deliberate pacing preserves every displayed sample for paired CSV export and avoids two independent free-running clocks. Slow clients reduce the playback rate. Disconnect cleanup waits for active SUMO operations even if the HTTP request is cancelled.

Vision projects the configured SUMO grid into linked canvas views. Static blocks, roads and vegetation are cached per camera. Vehicles and signal indicators use live positions, angle and controlled link states. Interpolation smooths consecutive observations. It does not change exported metrics. The inspector counts each incoming lane once even if several turns share it. Metrics remain available in browser memory until reset, another run or page exit. The original per-controller outputs stay on disk.

## Day 7 · Intervention timing

The comparison socket validates each command against both episodes before queuing it. Each episode owns its own Chaos instance, saved lane settings and SUMO vehicles. A directed edge identifies a road and a straight boundary-to-boundary path through the grid. The engine applies interventions after normal controller decisions and before advancing SUMO. It updates planned demand for injections and records events.json with a SHA-256 digest in the run manifest. Replay checks the schedule before applying it at the original times. chaos.json holds the final intervention state.

For a moving ambulance with priority enabled, TraCI supplies the next two signals. Requests extend at most 1.6 grid spacings ahead. A conflicting green may end after the configured minimum. A protected green due to end may be renewed one step at a time within the priority bound. The signal program retains its four-second yellow and two-second all-red phases. Normal vehicle safety rules still apply. Queues can delay passage even when priority is active.

## Day 8 · Communication failure model

Episode resolves pending outage or clear events before the decision at that timestamp. Cooperative.deliver samples directed links in stable receiver and sender order using an independent NumPy generator seeded by traffic seed and simulation milliseconds. Loss does not consume the demand or exploration random streams. Observation pooling excludes missing senders. An isolated receiver uses zero message features for a diagnostic model proposal and executes local gap-out instead. Training and reward exchange stay unchanged. The API exposes the same inference scores and message mask used to select the applied rule. Replay regenerates delivery from the checked event schedule and seed.

## Day 9 · Imported road networks

An optional osm section selects local checksum-pinned OSM XML and netconvert. The grid block stays in the shared configuration for compatibility. The importer retains passenger edges, simplifies geometry, joins nearby junctions, disables turnarounds and checks signal phases and speed against yellow duration. Only small networks compatible with protected single-approach programs, routable boundary edges and signal nodes are supported. The sealed network keeps the historical grid.net.xml filename even for OSM. Replay consumes those exact bytes. Vision projects imported lane polylines directly in both views and skips generated grid scenery. The straight-corridor event catalog is grid-specific. See [Day 9](DAY9.md).
