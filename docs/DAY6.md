# Day 6 · ENTROPY Vision

![Final synchronized fixed-time and cooperative traffic views](vision.png)

## Run locally

Run `./scripts/setup.sh` once, then `./scripts/vision.sh` and open [the dashboard](http://127.0.0.1:8765/). Use `./scripts/vision.sh --port 8766` if that port is already occupied. The launcher finds the last timestamped train and marl folders containing the corresponding completed .npz files. To select specific checkpoints use `python -m entropy serve --dqn-model PATH --marl-model PATH` in the activated environment. The server stays on loopback. Checkpoints are excluded from Git. Without them the two conventional controllers work and unavailable options are disabled.

## Compare two controllers

- Choose A and B. Choosing the same option as the other panel swaps them. Set traffic and seed before starting. Use Reset to unlock these inputs.
- Run or advance one step. Vision checks the replayed network and input hashes and displays one matched pair at a time. The displayed speed is a playback target. Browser and simulator throughput can limit it.
- Drag to pan both views. Scroll or use + and − to zoom. Recenter restores the default camera. The layer button switches between the 3D isometric projection and overhead view. The expand button focuses one side.
- Click a junction, or focus a map and press Enter to cycle through junctions. Compare signal stages, incoming traffic, halted counts and learned rule IDs at the same location. Escape clears the selection. The preview shows the network without live traffic. Buildings and vegetation are decorative. The renderer targets orthogonal synthetic grids and is not a geographic survey.
- Space toggles playback, right arrow advances a paused pair and R resets when the dashboard has focus. Keyboard controls on form elements take precedence. Closing the tab releases both sessions. Run again repeats the same settings from zero. Reset and page exit clear browser history. Local output folders remain.
- Analytics shows the current step's active vehicles, mean speed, halted vehicles and average road-lane queue. Arrivals, halted vehicle-seconds and modeled CO₂ accumulate from the start. The difference column is B minus A. Export produces one CSV row per side per displayed step with seed, controller and scenario. Intermediate exports include only observed steps.

## Observed results

The desktop browser check ran 600 one-second steps of normal traffic at seed 42. Fixed time and cooperative MARL each had 180 planned and departed vehicles. Each output used the same saved network and routes. This verifies consistency on one scenario. The [Day 4 study](DAY4.md) covers multiple seeds and all policies.

| Controller | Arrived | Incomplete | Waiting (vehicle-s) | Final active | Final halted |
|---|---:|---:|---:|---:|---:|
| Fixed time | 119 | 61 | 16,698 | 61 | 47 |
| Cooperative MARL | 141 | 39 | 8,046 | 39 | 16 |

The exported CSV contained 1,200 rows in synchronized pairs. Every original time-series metric matched the Day 4 reference numerically. The network, demand, configuration, time series, summary and completed-trip JSON matched byte for byte on both sides, as did the MARL action log. The screenshot shows the last frame. Its speed readings are instantaneous.

## Validation

- `python -m pytest -q -ra` passed all 39 tests in 83.78 seconds with zero skips. A disconnect test initially exposed cancellation during cleanup. Startup, stepping and teardown now finish safely across request cancellation.
- `./scripts/smoke_test.sh` completed the 120-second headless run. `python -m pip check` reported no broken requirements.
- Headless Chrome at 1360 × 820 exercised linked zoom, recentering, view switching, expand/restore, stepping, pause/resume, junction inspection, completed state, analytics and CSV download. The 390 × 844 mobile viewport exercised demand and seed changes, adaptive versus centralized DQN at rush-hour seed 89 for one step, and reset. No browser script exceptions were reported. This was viewport emulation, not physical device testing.

To repeat the browser check, start Vision with both checkpoints. In another activated terminal with Google Chrome installed, run

```bash
python -m pip install -r requirements-browser.txt
python scripts/verify_vision.py
```

The optional check writes screenshots and a CSV into outputs/vision. It needs two free session slots. No JavaScript build step is required. For long experiments, browser history grows with the number of steps. Use the headless benchmark for large studies.
