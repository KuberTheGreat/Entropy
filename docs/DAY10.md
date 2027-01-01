# Day 10 · ENTROPY 1.0 release verification

The live application and the public-facing case study have separate entry points. Use the [deployment guide](DEPLOYMENT.md) for setup, storage and rollback, the [user guide](GUIDE.md) for simulation and training, and the [API reference](API.md) for live clients. The static site can be distributed independently.

## Demonstration in two minutes

1. Open Vision with the grid, normal demand and seed 42. Compare fixed time with cooperative MARL. Press F to fill the screen and set vehicle size to 1.5×. The two simulators receive the same sealed inputs.
2. Exit large maps, select Chaos mode and dispatch an ambulance. Watch the request rings and signal colors. Show that the two sides can have different response times for the same route.
3. Trigger a blackout. Select a junction and compare the model proposal to the executed rule. Clear disruptions and watch delivery recover at the next decision.
4. Show the analytics and export the paired CSV. Reset before switching to Berkeley. Use the [case study](../portfolio/index.html) to explain the 60-run experiment, including where the adaptive baseline won.

## Tests performed

Native checks used macOS arm64, Python 3.11.18, Eclipse SUMO 1.29.0 and the existing trained checkpoints. The container used Linux arm64 through Docker Desktop Engine 29.3.1 and Compose 5.1.1. The native server used port 8765, and the isolated Compose project used 18770 on host loopback.

| Check | Observed result |
|---|---|
| [Hosted Linux CI](https://github.com/KuberTheGreat/Entropy/actions/runs/53104454358) | Passed on deployment commit 187048d, including tests, smoke and Compose probe |
| Dependency consistency | pip check found no broken requirements |
| Python suite | 47 passed in 75.09 s with no skips |
| Headless grid smoke | 120 s, 36 departed, 3 arrived, 33 active, zero teleports |
| Native and container deployment probes | Each passed HTTP asset checks and 20 lockstep intervals on both maps. Each finalized four sessions |
| Container replacement | Four baseline summaries remained after mounting the checkpoints. Eight summaries were present after four further runs |
| Container permissions | UID/GID 10001. Application and model directories were read-only. Output storage was writable |
| Native and container live API | Four simultaneous 600 s runs per environment. Each controller's full summary matched across environments |
| Vision in headless Chrome | All four scripts passed. The grid run exported 1,200 CSV rows. Berkeley, mobile, large maps, car sizing, emergency events, local fallback and recovery passed |
| Emergency corridor repeat | Eight matched trials reproduced the [Day 7](DAY7.md) travel times. Priority off → on in seconds was 247 → 84 fixed, 116 → 100 adaptive, 100 → 100 DQN and 116 → 100 MARL |
| Offline case study | Chrome loaded the source at 1440 px and single-file bundle at 390 px without network access. All three screenshots and twelve chart settings worked in both. All 48 displayed controller means matched the rounded Day 9 audit |

### Cross-platform check

Normal grid demand, seed 42, 180 planned vehicles per run. These are repeatability checks on one seed. For estimates across seeds, use [Day 4](DAY4.md) and [Day 9](DAY9.md).

| Controller | Arrived | Incomplete | Waiting (vehicle-s) | Teleports |
|---|---:|---:|---:|---:|
| Fixed time | 119 | 61 | 16,698 | 0 |
| Adaptive | 148 | 32 | 7,147 | 0 |
| DQN | 141 | 39 | 10,137 | 0 |
| Cooperative MARL | 141 | 39 | 8,046 | 0 |

## Release boundaries

The initial Linux build selected a mismatched SUMO data wheel and lacked native libraries required by the executables. Pinning eclipse-sumo and sumo-data together at 1.29.0 and installing the runtime libraries resolved the failure. The build checks all three binaries, and the deployment probe exercises actual traffic. The image uses a moving Python 3.11 base tag and distribution packages. Exact byte-for-byte rebuilds are not guaranteed.

The static portfolio contains recorded screenshots and rounded results. It needs no API connection. GitHub Pages publishing is manual. The simulator remains private and the models remain outside Git. No public service, public site or container registry upload was performed. The original benchmark studies remain historical results. Release testing reran the operational and emergency checks above.
