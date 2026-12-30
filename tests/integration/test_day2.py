from itertools import groupby
import json
from pathlib import Path

import pytest

from entropy.benchmark import benchmark
from entropy.controllers.adaptive import Adaptive
from entropy.experiment import run
from entropy import replay
from entropy.simulation.environment import Environment
from entropy.utils.config import load


@pytest.fixture
def cfg(tmp_path):
    return dict(load(Path("configs/smoke.yaml")), output_dir=str(tmp_path))


@pytest.mark.parametrize("dt", [1, .5])
def test_adaptive_clearance_and_bounds(cfg, tmp_path, dt):
    cfg["step_s"] = dt
    cfg["grid"]["lanes"] = 2
    folder = tmp_path/"trial"
    replay.prepare(folder, cfg, "rush-hour")
    with Environment(cfg, folder, Adaptive(6, 25, dt)) as env:
        frames = [env.step()["signals"] for _ in range(int(120/dt))]
    durations = set()
    for key in frames[0]:
        phases = [(state, len(list(group))*dt)
                  for state, group in groupby(row[key] for row in frames)]
        for i, (state, seconds) in enumerate(phases[:-1]):
            if i % 3 == 0:
                assert "G" in state and 6 <= seconds <= 25
                durations.add(seconds)
            elif i % 3 == 1:
                assert state == phases[i-1][0].replace("G", "y") and seconds == 4
            else:
                assert set(state) == {"r"} and seconds == 2
    assert min(durations) == 6 and max(durations) == 25


def test_replay_and_tamper(cfg):
    original = run(cfg, "normal", policy="adaptive")
    copy = run(cfg, "normal", policy="adaptive", source=original)
    for name in (*replay.FILES, "manifest.json", "timeseries.csv", "summary.json"):
        assert (original/name).read_bytes() == (copy/name).read_bytes()
    (copy/"demand.rou.xml").write_text("<routes/>")
    with pytest.raises(ValueError, match="checksum"):
        run(cfg, "normal", source=copy)


def test_paired_runs(cfg):
    root = benchmark(dict(cfg, duration_s=30), ["normal"], [1, 2])
    assert len((root/"runs.csv").read_text().splitlines()) == 5
    summary = json.loads((root/"paired.json").read_text())["normal"]
    assert summary["mean_completed_trip_s"]["n"] == 0
    assert summary["arrived"]["n"] == 2
    for seed in ("1", "2"):
        trial = root/"normal"/seed
        for name in (*replay.FILES, "manifest.json"):
            assert (trial/"inputs"/name).read_bytes() == (trial/"adaptive"/name).read_bytes()
            assert (trial/"inputs"/name).read_bytes() == (trial/"fixed_time"/name).read_bytes()


def test_legacy_import(cfg, tmp_path):
    import yaml
    original = tmp_path/"day1"
    cfg.pop("adaptive")
    replay.prepare(original, cfg, "normal")
    (original/"manifest.json").rename(tmp_path/"unused.json")
    (original/"run.yaml").write_text(yaml.safe_dump(dict(
        seed=42, controller="fixed_time", scenario="normal", sumo=replay.version())))
    folder = tmp_path/"copy"
    restored, scenario = replay.restore(original, folder)
    assert restored["adaptive"]["min_green_s"] == 6 and scenario == "normal"
    assert (folder/"manifest.json").exists() and not (original/"manifest.json").exists()
