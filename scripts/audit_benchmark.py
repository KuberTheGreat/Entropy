"""Verify a three- or four-policy experiment and plot seed-level waiting outcomes."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from matplotlib.figure import Figure


def audit(root: Path) -> None:
    policies = ("fixed_time", "adaptive", "dqn")
    if (root/"marl.npz").exists():
        policies += ("marl",)
    target = policies[-1]
    with (root/"runs.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    values = {}
    actions = Counter()
    trips = 0
    digests = {p: sha256((root/f"{p}.npz").read_bytes()).hexdigest() for p in policies[2:]}
    for row in rows:
        scenario, seed, policy = row["scenario"], row["seed"], row["controller"]
        trial = root/scenario/seed
        folder = trial/policy
        for name in ("grid.net.xml", "demand.rou.xml", "config.yaml", "manifest.json"):
            if (folder/name).read_bytes() != (trial/"inputs"/name).read_bytes():
                raise ValueError(f"Input mismatch at {folder/name}")
        recorded = json.loads((folder/"completed_trips_s.json").read_text())
        native = {t.get("id"): float(t.get("duration"))
                  for t in ET.parse(folder/"trips.xml").findall("tripinfo")}
        if native != recorded or len(native) != int(row["arrived"]):
            raise ValueError(f"Trip mismatch at {folder}")
        trips += len(native)
        if policy in digests:
            if sha256((folder/f"{policy}.npz").read_bytes()).hexdigest() != digests[policy]:
                raise ValueError(f"Model changed at {folder}")
            if policy == target:
                for _, decision in json.loads((folder/"actions.json").read_text()):
                    actions.update(decision.values() if policy == "marl" else [decision])
        group = values.setdefault(scenario, {}).setdefault(seed, {})
        if policy in group:
            raise ValueError(f"Duplicate {folder}")
        group[policy] = float(row["waiting_vehicle_s"])

    fig = Figure(figsize=(11, 4.6), layout="constrained")
    fig.suptitle("Accumulated waiting by demand and seed", fontsize=16)
    axes = fig.subplots(1, len(values), squeeze=False)[0]
    for ax, (scenario, cases) in zip(axes, values.items()):
        wins = Counter()
        for seed, group in cases.items():
            if set(group) != set(policies):
                raise ValueError(f"Incomplete trial {scenario}/{seed}")
            ax.plot(range(len(policies)), [group[p]/1000 for p in policies], color="#a0afbf", lw=1)
            wins.update(p for p in policies[:-1] if group[target] < group[p])
        for i, color in enumerate(["#55657a", "#007d78", "#e65020", "#7645ba"][:len(policies)]):
            samples = [group[policies[i]]/1000 for group in cases.values()]
            ax.scatter([i]*len(samples), samples, color=color, s=28, zorder=3)
        print(scenario, target, "waiting wins", dict(wins))
        ax.set_xticks(range(len(policies)), ["Fixed", "Adaptive", "DQN", "MARL"][:len(policies)])
        ax.set_title(scenario.title())
        ax.set_ylim(bottom=0)
        ax.set_xlim(-.3, len(policies)-.7)
        ax.grid(axis="y", alpha=.2)
        ax.spines[["right", "top"]].set_visible(False)
    axes[0].set_ylabel("Thousands of vehicle-seconds")
    fig.supxlabel("Each line follows one traffic seed. Vertical scales vary by panel.", fontsize=10)
    fig.savefig(root/"waiting_comparison.png", dpi=160)
    print(len(rows), "runs,", trips, "native trip durations verified.", target, "actions", dict(actions))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    audit(parser.parse_args().root)
