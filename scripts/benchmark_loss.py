"""Paired held-out communication trials. Run from the project root as a module."""
import argparse
import csv
import json
from pathlib import Path

from entropy.experiment import prepare_episode
from entropy.simulation.chaos import Chaos
from entropy.utils.config import load


def benchmark(model: Path, output: Path) -> None:
    cfg = load(Path("configs/default.yaml"))
    output.mkdir(parents=True)
    rows = []
    for seed in (11, 23, 42, 67, 89):
        source = None
        for loss in (0, 50, 100):
            folder = output / f"{seed}-{loss}"
            ep = prepare_episode(dict(cfg, seed=seed), "normal", policy="marl",
                                 source=source, destination=folder, model=model)
            if source is None:
                source = folder
            hashes = json.loads((folder/"manifest.json").read_text())["hashes"]
            assert hashes == json.loads((source/"manifest.json").read_text())["hashes"]
            ep.env.chaos = Chaos({}, ep.env.cfg)
            dropped = isolated = 0
            with ep.env as env:
                while not env.done:
                    now = env.time
                    if now == 120 and loss:
                        env.chaos.pending.append(dict(kind="loss", percent=loss, duration_s=120))
                    ep.step()
                    if now % 3 == 0:
                        details = env.controller.details.values()
                        missing = sum(len(d["missing"]) for d in details)
                        if 120 <= now < 240:
                            dropped += missing
                            isolated += sum(d["fallback"] for d in details)
                        else:
                            assert not missing
                ep.export()
            summary = ep.metrics.summary()
            rows.append(dict(seed=seed, loss=loss, dropped=dropped, isolated=isolated,
                             **{k: summary[k] for k in ("waiting_vehicle_s", "arrived", "incomplete",
                                                       "teleported_vehicles")}))
    with (output/"loss.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("model", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    benchmark(args.model, args.output)
