"""Paired, fixed-horizon headless experiments."""
import csv
import json
from shutil import copyfile
from pathlib import Path
from statistics import mean, stdev

from entropy import replay
from entropy.controllers.dqn import read_model
from entropy.experiment import run, stamp
from entropy.utils.logging import event

METRICS = ("arrived", "incomplete", "not_departed", "teleported_vehicles", "waiting_vehicle_s",
           "mean_queue_vehicles", "mean_completed_trip_s", "mean_speed_mps", "co2_mg")


def aggregate(pairs: list[tuple[dict, dict]], first: str = "fixed_time", second: str = "adaptive") -> dict:
    """Each seed has equal weight. Omit undefined measurements pairwise."""
    result = {}
    for key in METRICS:
        valid = [(a[key], b[key]) for a, b in pairs if None not in (a[key], b[key])]
        diff = [b-a for a, b in valid]
        result[key] = {
            "n": len(valid), first: mean(a for a, _ in valid) if valid else None,
            second: mean(b for _, b in valid) if valid else None,
            "delta": mean(diff) if diff else None,
            "delta_sd": stdev(diff) if len(diff) > 1 else None,
        }
    return result


def benchmark(cfg: dict, scenarios: list[str], seeds: list[int], model: Path | None = None,
              marl_model: Path | None = None) -> Path:
    if len(set(seeds)) != len(seeds) or len(seeds) < 2 or any(not 0 <= s < 2**31 for s in seeds):
        raise ValueError("Supply at least two distinct seeds in [0, 2147483647]")
    policies = ["fixed_time", "adaptive"]
    if model is not None:
        _, trained = read_model(model)
        if set(trained).intersection(seeds):
            raise ValueError("Benchmark seeds overlap DQN training seeds")
        policies.append("dqn")
    if marl_model is not None:
        if model is None:
            raise ValueError("Four-controller evaluation requires both --model and --marl-model")
        _, trained = read_model(marl_model, cooperative=True)
        if set(trained).intersection(seeds):
            raise ValueError("Benchmark seeds overlap MARL training seeds")
        policies.append("marl")
    root = Path(cfg["output_dir"]) / f"benchmark_{stamp()}"
    root.mkdir(parents=True)
    if model is not None:
        copyfile(model, root/"dqn.npz")
        model = root/"dqn.npz"
    if marl_model is not None:
        copyfile(marl_model, root/"marl.npz")
        marl_model = root/"marl.npz"
    checkpoints = {"dqn": model, "marl": marl_model}
    summary, comparisons, cooperative = {}, {}, {}
    with (root/"runs.csv").open("w", newline="") as stream:
        writer = None
        for scenario in scenarios:
            pairs = []
            for seed in seeds:
                trial = root / scenario / str(seed)
                inputs = trial / "inputs"
                case = dict(cfg, seed=seed)
                replay.prepare(inputs, case, scenario)
                results = []
                for policy in policies:
                    folder = run(case, scenario, policy=policy, source=inputs, destination=trial/policy,
                                 model=checkpoints.get(policy))
                    stats = json.loads((folder/"summary.json").read_text())
                    results.append(stats)
                    row = dict(scenario=scenario, seed=seed, controller=policy, **stats)
                    if writer is None:
                        writer = csv.DictWriter(stream, fieldnames=list(row))
                        writer.writeheader()
                    writer.writerow(row)
                    stream.flush()
                pairs.append(tuple(results))
            summary[scenario] = aggregate([(p[0], p[1]) for p in pairs])
            if model is not None:
                comparisons[scenario] = {
                    name: aggregate([(p[i], p[2]) for p in pairs], name, "dqn")
                    for i, name in enumerate(policies[:2])
                }
            if marl_model is not None:
                cooperative[scenario] = {
                    name: aggregate([(p[i], p[3]) for p in pairs], name, "marl")
                    for i, name in enumerate(policies[:3])
                }
    if cooperative:
        (root/"marl_vs_baselines.json").write_text(json.dumps(cooperative, indent=2))
    if comparisons:
        (root/"dqn_vs_baselines.json").write_text(json.dumps(comparisons, indent=2))
    (root/"paired.json").write_text(json.dumps(summary, indent=2))
    event("benchmark_completed", folder=root)
    return root
