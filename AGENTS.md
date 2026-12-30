# Working on ENTROPY

Build a reproducible urban mobility research platform. Preserve the component boundaries and research questions in docs. Day 5 includes the loopback HTTP and WebSocket backend. Stop before frontend development. Obtain explicit approval before building the frontend. Preserve the shared CLI/API episode engine, bounded listeners and clean SUMO shutdown. Keep training and benchmark seeds disjoint and audit all four controllers with the same saved traffic.

- Work from the repository root with .venv and Python 3.11. Support CPU-only macOS on Apple Silicon and Intel where feasible. Use free, open-source dependencies and pin direct versions in both dependency files.
- Keep changes project-local. Ask before system installation. Never commit secrets, virtual environments, generated networks, runs, caches or checkpoints.
- Use pathlib, typed public interfaces, focused modules, meaningful docstrings and JSON event logs. Keep YAML validated and explicit about units.
- Keep process ownership in simulation, policy in controllers and measurement in metrics. Use real SUMO and TraCI. Preserve protected greens, yellow and clearance. Never silently replace a simulator failure with synthetic observations.
- Run .venv/bin/python -m pytest -q -ra and ./scripts/smoke_test.sh after behavioral changes. Verify nine signals, real movement, native trip durations, shutdown and exports. Report failures, skips and display availability honestly.
- Preserve each run's inputs. Compare identical traffic across controllers, multiple paired seeds and held-out scenarios. Account for unfinished trips and teleports. Never invent metrics. Update docs/PROGRESS.md with evidence and blockers.
