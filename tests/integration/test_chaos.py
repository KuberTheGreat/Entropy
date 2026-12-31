from itertools import groupby
from pathlib import Path

import pytest
import sumolib

from entropy.experiment import prepare_episode, run
from entropy.simulation.chaos import Chaos, routes
from entropy.utils.config import load


def prepare(tmp_path, policy="fixed_time", duration=120):
    cfg = dict(load(Path("configs/smoke.yaml")), output_dir=str(tmp_path), duration_s=duration)
    ep = prepare_episode(cfg, "normal", policy=policy)
    net = sumolib.net.readNet(str(ep.env.folder/"grid.net.xml"))
    ep.env.chaos = Chaos(routes(net), cfg)
    return ep


def test_disruptions_restore_and_replay(tmp_path):
    ep = prepare(tmp_path)
    chaos = ep.env.chaos
    assert len(chaos.catalog) == 24
    edge = "B0B1"
    lane = chaos.catalog[edge]["lanes"][0]
    with ep.env as env:
        lanes = env.conn.lane
        baseline = lanes.getMaxSpeed(lane), lanes.getDisallowed(lane)
        chaos.pending.append(dict(kind="incident", edge=edge, duration_s=30))
        ep.step()
        assert lanes.getMaxSpeed(lane) == 2.
        chaos.pending.append(dict(kind="clear"))
        ep.step()
        assert lanes.getMaxSpeed(lane) == baseline[0]
        chaos.pending.append(dict(kind="closure", edge=edge, duration_s=30))
        ep.step()
        assert "passenger" in lanes.getDisallowed(lane)
        with pytest.raises(ValueError):
            chaos.validate(dict(kind="surge", edge=edge, duration_s=30))
        chaos.pending.append(dict(kind="surge", edge="A2B2", duration_s=30))
        while not env.done:
            ep.step()
        assert lanes.getDisallowed(lane) == baseline[1]
        assert chaos.surge is chaos.road is None
        assert chaos.injected == 10 and ep.metrics.planned == 46
        assert sum(k.startswith("chaos-") for k in ep.metrics.starts) == 10
    ep.export()
    copy = run(env.cfg, "normal", source=env.folder)
    for name in ("events.json", "timeseries.csv", "chaos.json"):
        assert (copy/name).read_bytes() == (env.folder/name).read_bytes()
    (copy/"events.json").write_text("[]")
    with pytest.raises(ValueError, match="event checksum"):
        run(env.cfg, "normal", source=copy)


@pytest.mark.parametrize("policy", ["fixed_time", "adaptive"])
def test_corridor_and_native_clearance(tmp_path, policy):
    ep = prepare(tmp_path, policy)
    chaos = ep.env.chaos
    ep.schedule = [dict(kind="ambulance", edge="A1B1", priority=True, time_s=3)]
    frames = []
    with ep.env as env:
        while not env.done:
            frames.append(ep.step())
            if env.time == 5:
                assert env.conn.vehicle.getVehicleClass("ambulance") == "emergency"
    assert chaos.mission["status"] == "arrived"
    assert chaos.mission["travel_s"] == ep.metrics.trips["ambulance"]
    assert not ep.metrics.teleports and not chaos.requested
    assert {s for f in frames for s in f["chaos"]["requested"]} == {"A1", "B1", "C1"}
    for key in frames[0]["signals"]:
        phases = [(s, len(list(g))) for s, g in groupby(f["signals"][key] for f in frames)]
        for i, (state, duration) in enumerate(phases[:-1]):
            if i % 3 == 0:
                assert "G" in state and 6 <= duration <= 25
            elif i % 3 == 1:
                assert state == phases[i-1][0].replace("G", "y") and duration == 4
            else:
                assert set(state) == {"r"} and duration == 2
