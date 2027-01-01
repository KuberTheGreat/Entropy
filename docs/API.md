# ENTROPY local API · v1

This server runs headless SUMO on the same machine as its clients. All simulations use the CLI episode engine. Only the operator supplies model and configuration paths. The same listener serves [ENTROPY Vision](DAY6.md) at the root path.

## Start

From the project root, activate the Python 3.11 environment after running `./scripts/setup.sh`. For fixed-time and adaptive control alone, run `python -m entropy serve`. For all controllers, use the checkpoints from the [training instructions](GUIDE.md#train-cooperative-agents-and-compare-all-four-controllers).

```bash
python -m entropy serve --config configs/default.yaml --port 8765 \
  --dqn-model "$DQN" --marl-model "$MARL"
```

The native listener binds to 127.0.0.1. The [Compose deployment](DEPLOYMENT.md) publishes the container port only on host loopback. Checkpoints are validated at startup. The default YAML supplies grid, timings, demand rates, horizon, step length, seed and output root. Use configs/smoke.yaml for 120 seconds or configs/demo.yaml for 0.1-second steps. All sessions on one server share the same experiment configuration except for seed and scenario.

## First session

In a second terminal with the same virtual environment active, run

```bash
API=http://127.0.0.1:8765/api/v1
curl -fsS "$API/health"
ID=$(curl -fsS "$API/sessions" -H 'Content-Type: application/json' \
  -d '{"controller":"adaptive","scenario":"normal","seed":42,"speed":5}' \
  | python -c 'import json,sys; print(json.load(sys.stdin)["id"])')
SESSION="$API/sessions/$ID"
curl -fsS "$SESSION/network"
curl -fsS "$SESSION/control" -H 'Content-Type: application/json' -d '{"action":"step"}'
curl -fsS "$SESSION/control" -H 'Content-Type: application/json' -d '{"action":"resume"}'
curl -fsS "$SESSION"
```

Press Ctrl+C in the server terminal for graceful shutdown. Closing a client leaves the simulation available for reconnection. To release one session early, POST `{"action":"stop"}` to its control endpoint.

## HTTP contract

All paths below start with `/api/v1`. Requests with bodies require JSON objects, Content-Type application/json and a maximum size of 8 KiB. Unknown fields are rejected. Success returns JSON except for the WebSocket upgrade.

| Method | Path | Result |
|---|---|---|
| GET | /health | Service status, configured controller availability, scenarios and active limit. SUMO is launched on creation |
| GET | /sessions | Session metadata in creation order |
| POST | /sessions | HTTP 201 after SUMO starts. Returns metadata for a paused session |
| GET | /sessions/{id} | Latest snapshot, including terminal state |
| GET | /sessions/{id}/network | Static lane polylines, junction coordinates, controlled lane IDs ordered by signal link index and SHA-256 hashes for input files |
| POST | /sessions/{id}/control | Acknowledged state after applying a control |
| GET | /sessions/{id}/stream | WebSocket upgrade for read-only live snapshots |

Creation fields are optional.

| Field | Values | Default |
|---|---|---|
| controller | fixed_time, adaptive, dqn, marl | fixed_time for new inputs, original controller for replay |
| scenario | low, normal, rush-hour | normal |
| seed | Integer 0–2147483647 | YAML seed |
| speed | Number 0.1–100, simulated seconds per wall second | 1 |
| replay | Retained session ID, mutually exclusive with seed and scenario | Generate new inputs |

To compare controllers, create one session and use its ID in subsequent requests, for example `{"replay":"SESSION_ID","controller":"marl"}`. This copies and verifies network, demand and YAML before starting at time zero. Same-controller learned replay verifies the original checkpoint. Switching controllers uses the server's configured model. Replay does not reproduce pauses or an early stop. Playback speed affects wall time only.

### Control commands

| Body | Allowed state | Effect |
|---|---|---|
| `{"action":"resume"}` | paused | Start advancing immediately |
| `{"action":"pause"}` | running | Wait for the current step, then pause |
| `{"action":"step"}` | paused | Advance one configured simulation interval |
| `{"action":"speed","speed":10}` | paused or running | Change pacing |
| `{"action":"stop"}` | paused or running | Close SUMO and export any collected steps |

Completed, stopped and failed sessions are terminal. The HTTP error body has an `error` string. Typical codes are 400 for invalid input, 403 for disallowed host or origin, 404 for an unknown ID, 409 for an unavailable controller, invalid transition or capacity conflict, and 413 for oversized requests. A runtime failure inside an existing simulation is reported as a failed snapshot with an error field. Inspect the local server log for details.

## WebSocket contract

Connect to `ws://127.0.0.1:8765/api/v1/sessions/{id}/stream`. The first message is the current snapshot. Later messages contain complete snapshots after updates. Send controls by HTTP. Sending data on this socket closes it. Each listener has one pending notification. Slow clients can skip intermediate snapshots and must use sequence gaps to detect this. A final snapshot precedes normal server closure of the stream. Reconnect to receive the latest state. Use the exported CSV for every step.

- Metadata contains id, controller, scenario, seed, step_s, duration_s, planned, run, status, sequence, time_s, speed and error. The run field names a directory under the configured output root.
- `frame.vehicles` maps each ID to position [x, y] in network meters, heading angle in SUMO degrees clockwise from north, speed in m/s, current consecutive waiting seconds and a modeled CO₂ rate in mg/s. Positions and lane shapes use the same coordinate system.
- `frame.signals` maps each junction to the SUMO link state string. Match character indices to controlled_lanes. Multiple turns may share a lane. `frame.lanes` contains count and queue for each non-internal lane.
- `frame.departed`, `frame.arrived` and `frame.teleports` are ID lists for the latest step. `frame.time` is its end time in seconds.
- `frame.metrics` holds the latest [Pulse row](GUIDE.md#reading-pulse) or null before the first step. `frame.decision` is null for conventional controllers and before the first learned decision. Otherwise it includes time_s and rules, a single integer for DQN or a junction-to-integer map for MARL. Rule definitions are in [architecture](ARCHITECTURE.md).
- `summary` is available after a nonempty run finalizes. For an early stop the elapsed horizon is shorter and incomplete includes future scheduled demand. A session stopped before stepping has no metric rows or summary.

## Verification and operating limits

With all four models or policies available and no other active sessions, run `python scripts/verify_api.py --port 8765` from the project environment. It creates four concurrent sessions on normal demand with seed 42, checks input hashes and consumes their WebSockets through completion at requested 50× playback. Add `--reference BENCHMARK_DIR/normal/42` to compare files byte for byte against a matched local benchmark. For a nondefault output directory supply `--output PATH`.

This is an unauthenticated local research service. Keep it on a trusted machine. It accepts localhost and 127.0.0.1 hostnames and restricts browser origins to the same host and port. It has no remote deployment, user isolation or durable session database. Four sessions may be active, including paused sessions. At most 16 are retained in memory. The oldest terminal entry is evicted first. Files remain on disk after eviction or restart. A finished session writes session.json with accepted commands and their simulation times. CLI replay can reuse the run directory after restart. No frame-rate guarantee is made.

## Vision comparison protocol

GET `/api/v1/vision` returns generated road geometry and the configured defaults without creating simulation sessions. Connect to `ws://127.0.0.1:8765/api/v1/compare` and send one JSON text message within 15 seconds, for example

```json
{"controllers":["fixed_time","marl"],"scenario":"normal","seed":42}
```

Choose two distinct available controllers. The server reserves two slots under the creation lock, prepares A, restores its checked inputs for B and verifies equality of the networks and hashes. The first reply has type ready, a network object, and two session snapshots in states ordered A then B. Send the literal text `step` once per interval. Each frame reply contains both updated snapshots at the same simulation time. The browser sends only one outstanding request. Sessions use manual stepping and therefore remain paused in the individual HTTP listings during playback. The browser tracks playback speed separately. Individual HTTP control returns 409 while the pair is owned by Vision.

The last frame contains both summaries. The server closes the socket on completion. Send `stop` or disconnect to stop both sessions early. A comparison error carries an error string and ends the pair. Unlike ordinary read-only session streams, the comparison socket owns the two SUMO children. A new comparison starts from zero.

### Vision interventions

Use a key from `geometry.roads` on GET `/api/v1/vision`. On the established comparison socket send one JSON text message in place of a step. Examples follow, one message per line.

```jsonl
{"event":{"kind":"ambulance","edge":"A1B1","priority":true}}
{"event":{"kind":"surge","edge":"A2B2","duration_s":30}}
{"event":{"kind":"closure","edge":"B0B1","duration_s":60}}
{"event":{"kind":"clear"}}
{"event":{"kind":"incident","edge":"B2C2","duration_s":120}}
```

Wait for the paired frame before sending another command. Accepted frames include the event with its pre-step time_s. Each state's frame.chaos includes road, surge, ambulance, requested junction IDs, rerouted and injected counts. A rejected intervention returns type rejected and an error string. Both clocks remain unchanged and the socket stays open. Durations are 30, 60 or 120 seconds. After 64 logged commands only clear is accepted. See [Day 7](DAY7.md) for route conflicts and limits.

### Communication loss

With one cooperative MARL controller in the comparison, send `{"event":{"kind":"loss","percent":50,"duration_s":120}}`. Percent accepts integer 50 or 100. Duration accepts 30, 60 or 120 seconds. Both schedules record the event, but only MARL exchanges messages. One outage can coexist with road events and surges. A clear command cancels all three. The active interval is in frame.chaos.fault with an exclusive until_s.

For MARL, frame.decision.agents maps junction IDs to scores in rule order, proposed rule, fallback flag, received and missing sender IDs, active served count, halted served count, opposing queue and mean neighbor_volume and neighbor_queue (null when isolated). The executed rule is in frame.decision.rules. The snapshot persists until the next decision. See [Day 8](DAY8.md).

### Road networks

GET `/api/v1/vision?network=berkeley` previews Berkeley. Include `"network":"berkeley"` in the initial comparison object for the same roads. Omit the field or use default for the server configuration. The browser cannot supply a filesystem path. For a different validated OSM source, start `./scripts/vision.sh --config configs/berkeley.yaml` with your configuration substituted. Normal HTTP sessions use the server configuration.

OSM geometry includes osm=true and paths with junction endpoints for rendering. Lanes retain the original sample points. Junction keys remain SUMO IDs, displayed as sorted S1, S2 and so on in the inspector. The OSM comparison supports message loss and clear. Grid-specific directed interventions require the research grid.
