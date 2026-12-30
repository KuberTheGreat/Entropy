import csv
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import pytest

from entropy.experiment import run
from entropy.controllers.fixed_time import FixedTime
from entropy.simulation import network, demand
from entropy.simulation.environment import Environment
from entropy.utils.config import load


@pytest.fixture
def cfg(tmp_path):
    return dict(load(Path("configs/smoke.yaml")), output_dir=str(tmp_path))


def test_reproducibility(cfg, tmp_path):
    a, b = tmp_path / "a.xml", tmp_path / "b.xml"
    net = network.generate(cfg, a)
    network.generate(cfg, b)
    assert a.read_bytes() == b.read_bytes()
    assert len(net.getTrafficLights()) == 9
    assert len(net.getEdges()) == 48
    for edge in net.getEdges():
        assert edge.getFromNode() in [e.getToNode() for e in edge.getToNode().getOutgoing()]
    for scenario, expected in [("low", 12), ("normal", 36), ("rush-hour", 72)]:
        assert demand.generate(net, cfg, scenario, a) == expected
        demand.generate(net, cfg, scenario, b)
        assert a.read_bytes() == b.read_bytes()
        demand.generate(net, dict(cfg, seed=3), scenario, b)
        assert a.read_bytes() != b.read_bytes()


def test_live_phases_and_cleanup(cfg, tmp_path):
    cfg["grid"]["lanes"] = 2
    cfg["signal"]["green_s"] = 10
    net = network.generate(cfg, tmp_path / "grid.net.xml")
    demand.generate(net, cfg, "normal", tmp_path / "demand.rou.xml")
    with pytest.raises(RuntimeError, match="interrupt"):
        with Environment(cfg, tmp_path, FixedTime()) as env:
            samples = [env.step() for _ in range(18)]
            assert len(samples[0]["signals"]) == 9
            assert len(samples[0]["lanes"]) == 96
            for signal in samples[0]["signals"]:
                states = [sample["signals"][signal] for sample in samples]
                assert states[:10] == [states[0]] * 10 and "G" in states[0]
                assert states[10:14] == [states[0].replace("G", "y")] * 4
                assert all(set(s) == {"r"} for s in states[14:16])
                assert "G" in states[16] and states[16] != states[0]
            positions = {s["vehicles"]["v0"]["position"] for s in samples if "v0" in s["vehicles"]}
            assert len(positions) > 1
            raise RuntimeError("interrupt")
    assert env.process.poll() == 0 and env.conn is None


def test_headless(cfg, monkeypatch):
    monkeypatch.delenv("DISPLAY", raising=False)
    folder = run(cfg, "normal")
    for name in ["volume.png", "queue.png", "waiting.png"]:
        assert (folder / name).read_bytes().startswith(b"\x89PNG")
    rows = list(csv.DictReader((folder / "timeseries.csv").read_text().splitlines()))
    assert len(rows) == 120 and float(rows[-1]["time_s"]) == 120
    result = json.loads((folder / "summary.json").read_text())
    trips = json.loads((folder / "completed_trips_s.json").read_text())
    assert trips == {t.get("id"): float(t.get("duration"))
                     for t in ET.parse(folder / "trips.xml").findall("tripinfo")}
    assert result["arrived"] == len(trips) > 0
    assert result["incomplete"] + result["arrived"] == 36
    assert result["co2_mg"] > 0 and result["waiting_vehicle_s"] > 0
    assert result["teleported_vehicles"] == 0


def test_repeatable_half_second_run(cfg):
    cfg["step_s"] = .5
    first, second = run(cfg, "low"), run(cfg, "low")
    for name in ("grid.net.xml", "demand.rou.xml", "timeseries.csv", "summary.json"):
        assert (first / name).read_bytes() == (second / name).read_bytes()
    assert len((first / "timeseries.csv").read_text().splitlines()) == 241
