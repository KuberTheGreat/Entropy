# Research roadmap

1. **Simulation foundation.** ENTROPY Core runs SUMO and ENTROPY Pulse measures traffic.
2. **Adaptive traffic control and baseline benchmarking.** Completed the local actuated baseline and paired replay in ENTROPY Lab. See [Day 2](DAY2.md).
3. **Deep Q-Network training.** Trained one centralized agent and evaluated it against both baselines. See [Day 3](DAY3.md).
4. **Cooperative multi-agent reinforcement learning.** Trained nine agents with shared parameters and one-hop messages. See [Day 4](DAY4.md).
5. **Backend and real-time simulation API.** Implemented local HTTP controls, WebSocket state and replay. See [Day 5](DAY5.md).
6. **Interactive frontend.** ENTROPY Vision will show conventional and AI-controlled digital twins side by side in a dark mission-control interface with electric orange (#FF6B35) accents.
7. **Chaos mode and emergency corridors.** ENTROPY Chaos will inject accidents, closures and demand surges and test dynamic green corridors.
8. **Fault tolerance and agent explainability.** Simulate message loss and inspect individual decisions.
9. **Controlled research experiments.** Import OpenStreetMap networks, measure congestion, travel time and emissions, and quantify uncertainty.
10. **Deployment, documentation and portfolio presentation.** Publish reproducible local workflows, limitations and supported findings.

## Research questions

- RQ1: Can cooperative reinforcement learning outperform fixed-time and adaptive traffic controllers?
- RQ2: Can trained agents generalize to previously unseen traffic demand and disruptions?
- RQ3: How resilient is decentralized intelligence when communication between agents fails?

Freeze network, demand and disruptions within each paired trial. Use multiple random seeds, fixed-time and adaptive baselines, held-out demand and disruption scenarios, and separate training and evaluation. Report incomplete trips and teleports alongside all objectives.
