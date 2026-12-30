import json
from itertools import groupby
from pathlib import Path

import numpy as np
import pytest

from entropy import replay
from entropy.benchmark import benchmark
from entropy.controllers.cooperative import Cooperative
from entropy.controllers.dqn import read_model
from entropy.experiment import run
from entropy.simulation.environment import Environment
from entropy.training import Learner, train, train_marl
from entropy.utils.config import load


def test_grid_messages_and_clearance(tmp_path):
    cfg = load(Path("configs/smoke.yaml"))
    folder = tmp_path/"grid"
    replay.prepare(folder, cfg, "rush-hour")
    team = Cooperative(cfg, Learner(9, True).weights)
    frames = []
    received = False
    with Environment(cfg, folder, team) as env:
        assert sorted(map(len, team.neighbors)) == [2]*4 + [3]*4 + [4]
        for i, neighbors in enumerate(team.neighbors):
            assert i not in neighbors and all(i in team.neighbors[j] for j in neighbors)
        while not env.done:
            if len(frames) % 3 == 0:
                team.decide(env.time)
            obs = env.step()
            frames.append(obs["signals"])
            if len(frames) % 3 == 0:
                state = team.observe(obs)
                received |= bool(state[:, -2:].any())
                for j, ids in enumerate(team.neighbors):
                    assert state[j, -1] == pytest.approx(team.queues(obs)[ids].mean()/10)
    assert received
    for key in team.keys:
        phases = [(s, len(list(group))) for s, group in groupby(f[key] for f in frames)]
        for i, (state, duration) in enumerate(phases[:-1]):
            if i % 3 == 0:
                assert "G" in state and 6 <= duration <= 25
            elif i % 3 == 1:
                assert state == phases[i-1][0].replace("G", "y") and duration == 4
            else:
                assert set(state) == {"r"} and duration == 2


def test_training_benchmark_and_checkpoint(tmp_path):
    cfg = dict(load(Path("configs/smoke.yaml")), output_dir=str(tmp_path))
    model = train_marl(cfg, 1, 800)/"marl.npz"
    weights, seeds = read_model(model, cooperative=True)
    assert seeds == [800]
    assert not np.array_equal(weights[0], Learner(800, True).weights[0])
    with pytest.raises(ValueError, match="checkpoint"):
        read_model(model)
    central = train(cfg, 2, 501)/"dqn.npz"
    with pytest.raises(ValueError, match="overlap"):
        benchmark(cfg, ["normal"], [800, 42], central, model)
    root = benchmark(dict(cfg, duration_s=60), ["normal"], [11, 42], central, model)
    stats = json.loads((root/"marl_vs_baselines.json").read_text())["normal"]
    assert set(stats) == {"fixed_time", "adaptive", "dqn"}
    assert all(pair["arrived"]["n"] == 2 for pair in stats.values())
    trial = root/"normal"/"42"
    for name in replay.FILES:
        assert len({(folder/name).read_bytes() for folder in trial.iterdir()}) == 1
    original = trial/"marl"
    copy = run(cfg, "normal", policy="marl", source=original)
    for name in ("actions.json", "summary.json", "timeseries.csv"):
        assert (original/name).read_bytes() == (copy/name).read_bytes()
    actions = json.loads((copy/"actions.json").read_text())
    assert len(actions) == 20 and all(len(rules) == 9 for _, rules in actions)
