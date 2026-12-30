import json
from pathlib import Path

import numpy as np
import pytest

from entropy.benchmark import benchmark
from entropy.controllers.dqn import read_model
from entropy.experiment import run
from entropy.training import train, Learner
from entropy.utils.config import load


def test_real_training_evaluation_and_replay(tmp_path):
    cfg = dict(load(Path("configs/smoke.yaml")), output_dir=str(tmp_path))
    model = train(cfg, 2, 501)/"dqn.npz"
    weights, seeds = read_model(model)
    assert seeds == [501, 502]
    assert not np.array_equal(weights[0], Learner(501).weights[0])
    with pytest.raises(ValueError, match="overlap"):
        benchmark(cfg, ["low"], [501, 7], model)
    root = benchmark(dict(cfg, duration_s=60), ["normal"], [1, 2], model)
    stats = json.loads((root/"dqn_vs_baselines.json").read_text())["normal"]
    assert set(stats) == {"fixed_time", "adaptive"}
    assert stats["adaptive"]["arrived"]["n"] == 2
    trial = root/"normal"/"1"
    for name in ["grid.net.xml", "demand.rou.xml", "config.yaml"]:
        for policy in ["fixed_time", "adaptive", "dqn"]:
            assert (trial/policy/name).read_bytes() == (trial/"inputs"/name).read_bytes()
    source = trial/"dqn"
    copied = run(cfg, "normal", policy="dqn", source=source)
    assert len(json.loads((source/"actions.json").read_text())) == 20
    for name in ("timeseries.csv", "actions.json", "summary.json"):
        assert (source/name).read_bytes() == (copied/name).read_bytes()
    (copied/"dqn.npz").write_bytes(b"modified")
    with pytest.raises(ValueError, match="checksum"):
        run(cfg, "normal", policy="dqn", source=copied)


def test_dqn_live_clearance(tmp_path):
    from itertools import groupby
    from entropy import replay
    from entropy.controllers.dqn import DQN
    from entropy.simulation.environment import Environment

    cfg = dict(load(Path("configs/smoke.yaml")), step_s=.5)
    path = tmp_path/"signals"
    replay.prepare(path, cfg, "rush-hour")
    agent = DQN(cfg, Learner(3).weights)
    frames = []
    with Environment(cfg, path, agent) as env:
        while not env.done:
            if len(frames) % 6 == 0:
                agent.decide(env.time, len(frames)//6 % 3)
            frames.append(env.step()["signals"])
    assert len(frames[0]) == 9
    for key in frames[0]:
        phases = [(state, len(list(group))*.5)
                  for state, group in groupby(row[key] for row in frames)]
        for i, (state, seconds) in enumerate(phases[:-1]):
            if i % 3 == 0:
                assert "G" in state and 6 <= seconds <= 25
            elif i % 3 == 1:
                assert state == phases[i-1][0].replace("G", "y") and seconds == 4
            else:
                assert set(state) == {"r"} and seconds == 2
