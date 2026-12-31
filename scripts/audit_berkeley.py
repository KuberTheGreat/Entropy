"""Verify the 60-run Berkeley design and report paired t intervals versus fixed time."""
import argparse
from hashlib import sha256
import json
from math import sqrt
from pathlib import Path
from statistics import mean, stdev
import xml.etree.ElementTree as ET

import yaml

from entropy import replay
from entropy.benchmark import METRICS
from entropy.controllers.dqn import read_model
from entropy.utils.config import load

SEEDS = (11, 23, 42, 67, 89)
POLICIES = ("fixed_time", "adaptive", "dqn", "marl")


def paired(values: list[float], reference: list[float]) -> dict:
    """Two-sided nominal 95% interval for five independent paired differences."""
    if len(values) != 5 or len(reference) != 5:
        raise ValueError("This design requires five matched seeds")
    diffs = [v-r for v, r in zip(values, reference)]
    half = 2.7764451052*stdev(diffs)/sqrt(5)
    delta = mean(diffs)
    return dict(mean=mean(values), delta=delta, low=delta-half, high=delta+half)


def audit(roots: list[Path]) -> dict:
    cfg = load(Path("configs/berkeley.yaml"))
    models, results = {}, {}
    trips = 0
    for scenario in cfg["vehicles_per_hour"]:
        candidates = [root/scenario for root in roots if (root/scenario).is_dir()]
        if len(candidates) != 1:
            raise ValueError(f"Supply one benchmark for {scenario}")
        scenario_dir = candidates[0]
        data = {p: [] for p in POLICIES}
        for seed in SEEDS:
            case = scenario_dir/str(seed)
            source = case/"inputs"
            if load(source/"config.yaml") != dict(cfg, seed=seed):
                raise ValueError(f"Unexpected experiment config in {case}")
            for policy in POLICIES:
                folder = case/policy
                meta = yaml.safe_load((folder/"run.yaml").read_text())
                if (meta["seed"], meta["scenario"], meta["controller"]) != (seed, scenario, policy):
                    raise ValueError(f"Mislabeled run in {folder}")
                for name in replay.FILES:
                    raw = (folder/name).read_bytes()
                    if raw != (source/name).read_bytes() or sha256(raw).hexdigest() != replay.describe(source)["hashes"][name]:
                        raise ValueError(f"Unmatched {name} in {folder}")
                if policy in ("marl", "dqn"):
                    file = folder/f"{policy}.npz"
                    digest = sha256(file.read_bytes()).hexdigest()
                    _, trained = read_model(file, policy == "marl")
                    if (digest != models.setdefault(policy, digest) or digest != meta["model_sha256"]
                            or set(trained).intersection(SEEDS)):
                        raise ValueError(f"Unexpected checkpoint in {folder}")
                row = json.loads((folder/"summary.json").read_text())
                native = {t.get("id"): float(t.get("duration")) for t in ET.parse(folder/"trips.xml").iter("tripinfo")}
                if (native != json.loads((folder/"completed_trips_s.json").read_text())
                        or len(native) != row["arrived"] or row["duration_s"] != 600
                        or row["arrived"] + row["incomplete"] != replay.planned(source)):
                    raise ValueError(f"Trip accounting mismatch in {folder}")
                trips += len(native)
                data[policy].append(row)
        results[scenario] = {
            p: {metric: paired([r[metric] for r in data[p]], [r[metric] for r in data["fixed_time"]])
                for metric in METRICS} for p in POLICIES}
    return dict(models=models, trips=trips, scenarios=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("roots", nargs="+", type=Path)
    print(json.dumps(audit(parser.parse_args().roots), indent=2))
