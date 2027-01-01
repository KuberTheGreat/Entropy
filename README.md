# ENTROPY · Cooperative traffic control

[![Verify ENTROPY](https://github.com/KuberTheGreat/Entropy/actions/workflows/verify.yml/badge.svg)](https://github.com/KuberTheGreat/Entropy/actions/workflows/verify.yml)

**Can traffic signals trained on a regular grid coordinate on real streets?** ENTROPY compares four controllers on matched traffic in Eclipse SUMO. Its browser dashboard streams two live simulations side by side and lets you inspect decisions, interrupt communications and dispatch an ambulance.

[Try the interactive replay](https://kuberthegreat.github.io/Entropy/#demo) · [Deployment](docs/DEPLOYMENT.md) · [Experiment results](docs/DAY9.md) · [Architecture](docs/ARCHITECTURE.md) · [API](docs/API.md)

![Two controllers responding to the same ambulance dispatch in ENTROPY Vision](docs/chaos.png)

## Try it

**No installation.** [Play the ten-minute SUMO recording](https://kuberthegreat.github.io/Entropy/#demo). Switch between all four controllers, scrub the timeline, inspect a junction or change the camera. The replay shows one research-grid seed. The charts below it summarize the separate Berkeley experiment. For offline viewing, open `portfolio/index.html` from a complete checkout.

**Live simulation.** With Docker Compose installed and running, start from the repository root.

```sh
docker compose up --build -d --wait
```

Open [Vision](http://127.0.0.1:8765/) or [Berkeley](http://127.0.0.1:8765/?network=berkeley). A fresh checkout includes fixed-time and adaptive control. [Train and mount the two learned policies](docs/DEPLOYMENT.md#enable-all-four-controllers) for DQN and cooperative MARL. Stop with `docker compose down`. For native macOS setup, see the [user guide](docs/GUIDE.md).

1. Run a comparison and press **F** for large maps. Use the car button to enlarge vehicles without changing the zoom.
2. On the research grid, open **Chaos mode → Ambulance**. Dispatch on A1 → B1 and compare travel and stopped time. Green rings mark priority requests.
3. With MARL loaded, apply **Message loss → Blackout**. Inspect a junction to see the proposed rule, missing neighbors and local fallback. Clear disruptions to restore communication.
4. Switch to **Analytics** to compare cumulative waiting, throughput and emissions. Export the paired time series as CSV.

## What the experiment found

The same grid-trained checkpoints ran on eight Berkeley signals without retraining. In the rush-hour scenario, cooperative MARL reduced mean waiting by **42.0%** versus fixed time. The simple adaptive controller recorded the lowest mean wait. The paired interval for MARL minus adaptive included zero, so these trials cannot resolve which performs better.

| Berkeley rush hour | Wait (vehicle-s) | Arrivals | Incomplete | Mean trip (s) | CO₂ (kg) |
|---|---:|---:|---:|---:|---:|
| Fixed time | 27,594.0 | 254.0 | 106.0 | 146.5 | 90.30 |
| Adaptive | 15,501.6 | 290.6 | 69.4 | 113.5 | 72.52 |
| Central DQN | 21,538.6 | 266.4 | 93.6 | 133.3 | 84.08 |
| Cooperative MARL | 16,011.8 | 286.6 | 73.4 | 115.9 | 74.60 |

Means over five paired seeds, 360 scheduled vehicles per run and a 600-second cutoff. Trip duration covers finishers. Demand and signal timings are synthetic. CO₂ is modeled. Two of eight MARL agents used local fallback throughout. [Full 60-run study, uncertainty and reproduction](docs/DAY9.md).

![Simulated traffic on imported Berkeley streets](docs/berkeley.png)

Map data [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0. See [source, filtering and limitations](data/README.md).

## Engineering

- **Simulation** · Python 3.11 controls SUMO 1.29.0 through TraCI. The CLI and HTTP service share one episode engine. SHA-256 manifests preserve matched network, route and configuration inputs for replay.
- **Learning** · NumPy implements a centralized DQN and parameter-sharing multi-agent Q-learning. Each junction selects a release rule every three seconds. Local timing constraints preserve minimum greens and native clearance transitions.
- **Vision** · An aiohttp WebSocket sends synchronized snapshots to linked Canvas views. A comparison owns both simulator processes and closes them on disconnect.
- **Delivery** · CPU-only Docker Compose deployment with a private listener, persistent run storage and optional read-only checkpoints. A separate static report can be published without exposing the simulator.

| Read more | Evidence |
|---|---|
| [User guide](docs/GUIDE.md) · [API contract](docs/API.md) | Setup, training, replay, metric definitions and exports |
| [Baseline](docs/DAY2.md) · [DQN](docs/DAY3.md) · [MARL](docs/DAY4.md) | Training design and held-out grid benchmarks |
| [Live API](docs/DAY5.md) · [Vision](docs/DAY6.md) | Session ownership, synchronization and browser checks |
| [Emergency priority](docs/DAY7.md) · [Communication loss](docs/DAY8.md) | Matched interventions, agent scores and fallback |
| [Berkeley](docs/DAY9.md) · [Release verification](docs/DAY10.md) | Audited durations, statistical limits and deployment tests |

ENTROPY is a simulation research project. The live API has no authentication. Keep it on a trusted host and publish only the [static case study](docs/DEPLOYMENT.md#publish-the-static-case-study).
