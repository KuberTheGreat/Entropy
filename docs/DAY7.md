# Day 7 · Chaos mode and emergency corridors

Start `./scripts/vision.sh`, open [Vision](http://127.0.0.1:8765/) and select **Chaos mode**. With the default pair, select **Ambulance**, A1 → B1 and **Green corridor**, then **Dispatch**. The blue cross follows the ambulance on both maps. Green rings show requests. Read the traffic lights for actual permission to proceed. Compare travel time and stopped time on each map. To run a control, reset and repeat at the same simulation time with Green corridor unchecked.

![An ambulance approaches A1 with priority requests at A1 and B1 in both simulations](chaos.png)

Choose a directed road from the menu or click a junction to select an outgoing road. Applying an event starts an idle comparison, advances a paused comparison one step or targets the next available step during playback. Each side receives the same command. Use pause and step for precise timing.

- **Incident** caps speed at 2 m/s on that road to model accident congestion. No physical collision is generated.
- **Closure** bars passenger traffic in that direction and requests reroutes for affected traffic.
- **Surge** schedules one additional car every three seconds along the highlighted through route.
- **Clear disruptions** restores the saved lane settings and ends further surge injections. Existing cars and the ambulance remain in the simulation.

Choose 30, 60 or 120 seconds. One road disruption and one surge can coexist. Each run supports one ambulance. Its path stays reserved against closures until reset. The ambulance may queue before insertion. Priority never grants permission to drive through red. The event log downloads JSON with accepted commands and both current outcomes. Export saves paired time series as CSV. Server runs retain checked event schedules for replay, separate from the browser download.

## Matched emergency trial

With all four controllers available, run `.venv/bin/python scripts/verify_corridors.py` against the local server. See `outputs/corridors.csv`. Eight 600-second runs shared the same hashed normal traffic inputs, seed 42. Dispatch at 3 s on A1B1, surge at 15 s on A2B2 for 30 s, close B0B1 at 22 s for 60 s and slow B2C2 at 95 s for 60 s. Only priority changed within each controller pair. Each run planned 180 baseline vehicles, ten extra cars and one ambulance. Each recorded one reroute and zero teleports.

Each cell shows **priority off → on**. Travel starts at ambulance departure. Network wait is cumulative across the simulation.

| Controller | Ambulance travel (s) | Vision ambulance wait (s) | Network wait (vehicle-s) | Arrived | Incomplete |
|---|---:|---:|---:|---:|---:|
| Fixed-time | 247 → 84 | 169 → 14 | 20,064 → 18,090 | 131 → 135 | 60 → 56 |
| Adaptive | 116 → 100 | 42 → 26 | 7,602 → 7,581 | 157 → 159 | 34 → 32 |
| DQN | 100 → 100 | 26 → 26 | 12,523 → 12,523 | 143 → 143 | 48 → 48 |
| Cooperative MARL | 116 → 100 | 42 → 26 | 9,818 → 9,329 | 149 → 155 | 42 → 36 |

All eight travel times matched SUMO tripinfo durations. Vision counts samples below 0.1 m/s including the initial stationary sample. Its wait was one second higher than native tripinfo waitingTime in each run. Fixed-time showed the largest travel reduction, 163 seconds. DQN showed no change. This single seed, route and schedule demonstrate behavior only. Broader conclusions require paired trials across more seeds and routes.

## Verification

- `.venv/bin/python -m pytest -q -ra` passed 43 tests in 87.27 s, no skips. Coverage includes replay integrity, restoration, signal timing and paired rejection without advancing either clock.
- `./scripts/smoke_test.sh` completed 120 s in SUMO. All 36 departed, three arrived, 33 remained active and zero teleported.
- `.venv/bin/python scripts/verify_vision.py` passed in headless Chrome, including 600 s of paired playback, 1,200 CSV rows, inspection, analytics, mobile layout and reset.
- `.venv/bin/python scripts/verify_chaos.py` passed in headless Chrome. It dispatched an ambulance, verified a conflicting closure was rejected, applied a valid closure, exercised surge, clear and incident at 390 px, and checked the five-event JSON export and reset.

Fault tolerance and agent explainability remain future work.
