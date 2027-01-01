# Research roadmap

1. **Simulation foundation.** ENTROPY Core runs SUMO and ENTROPY Pulse measures traffic.
2. **Adaptive traffic control and baseline benchmarking.** Completed the local actuated baseline and paired replay in ENTROPY Lab. See [Day 2](DAY2.md).
3. **Deep Q-Network training.** Trained one centralized agent and evaluated it against both baselines. See [Day 3](DAY3.md).
4. **Cooperative multi-agent reinforcement learning.** Trained nine agents with shared parameters and one-hop messages. See [Day 4](DAY4.md).
5. **Backend and real-time simulation API.** Implemented local HTTP controls, WebSocket state and replay. See [Day 5](DAY5.md).
6. **Interactive frontend.** ENTROPY Vision now compares synchronized SUMO simulations in the browser with linked maps and analytics. See [Day 6](DAY6.md).
7. **Chaos mode and emergency corridors.** Vision supports matched incidents, closures, surges and ambulance priority. See [Day 7](DAY7.md).
8. **Fault tolerance and agent explainability.** Vision simulates partial and total message loss and explains applied agent rules. See [Day 8](DAY8.md).
9. **Controlled research experiments.** Completed 60 matched Berkeley trials with paired uncertainty. See [Day 9](DAY9.md).
10. **Deployment, documentation and portfolio presentation.** Added a private Compose deployment, continuous verification and an offline case study. See [Day 10](DAY10.md).

## Research questions

- RQ1: Can cooperative reinforcement learning outperform fixed-time and adaptive traffic controllers?
- RQ2: Can trained agents generalize to previously unseen traffic demand and disruptions?
- RQ3: How resilient is decentralized intelligence when communication between agents fails?

Freeze network, demand and disruptions within each paired trial. Use multiple random seeds, fixed-time and adaptive baselines, held-out demand and disruption scenarios, and separate training and evaluation. Report incomplete trips and teleports alongside all objectives.

## Proposed next phases

These are design proposals. The existing 3×3 grid remains the reference for historical comparisons.

1. **ENTROPY Studio.** Start with a private scenario editor for grid dimensions, signal timing, demand, seed and controller presets. Add a network preview, configuration validation and saved experiment recipes. Verify replay, runtime and memory on 3×3 and 5×5 before offering larger presets. Compare equivalent demand per entry and distinguish new evaluation runs from retrained checkpoints.
2. **Lane-aware streets.** Introduce per-road lane counts, dedicated turn lanes, one-way links and merges. Render vehicles along lane centerlines and audit legal turns and protected signal movements. Test whether observations normalized by lane capacity improve transfer.
3. **Roundabouts.** Start with single-lane yield-controlled roundabouts. Measure entry delay, circulating flow and spillback at adjacent signals. Only allocate signal agents to controlled intersections.
4. **Grade separation.** Add bridge levels, underpasses, ramps and merge behavior. Test that vehicles cannot turn at crossings on different levels. Use elevation-aware rendering and compare throughput, detour distance and downstream queues under matched demand.
