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


def test_message_loss_recovery_and_replay(tmp_path):
    from entropy.experiment import prepare_episode
    from entropy.simulation.chaos import Chaos

    cfg = dict(load(Path("configs/smoke.yaml")), output_dir=str(tmp_path))
    model = tmp_path/"marl.npz"
    np.savez(model, format=2, seeds=[800],
             **{f"w{i}": w for i, w in enumerate(Learner(9, True).weights)})
    ep = prepare_episode(cfg, "normal", policy="marl", model=model)
    chaos = ep.env.chaos = Chaos({}, cfg)
    with ep.env as env:
        team = env.controller
        with pytest.raises(ValueError):
            chaos.validate(dict(kind="loss", percent=True, duration_s=30))
        while not env.done:
            now = env.time
            if now in (3, 36):
                chaos.pending.append(dict(kind="loss", percent=100 if now == 3 else 50, duration_s=30))
            if now == 39:
                chaos.pending.append(dict(kind="clear"))
            ep.step()
            if now % 3:
                continue
            missing = sum(len(d["missing"]) for d in team.details.values())
            if 3 <= now < 33:
                assert missing == 24 and set(team.rules.values()) == {0}
            elif now == 36:
                assert 0 < missing < 24
            else:
                assert missing == 0
            for key, d in team.details.items():
                assert d["fallback"] == (not d["received"])
                assert d["proposed"] == np.argmax(d["scores"])
                assert team.rules[key] == (0 if d["fallback"] else d["proposed"])
        ep.export()
    copy = run(cfg, "normal", policy="marl", source=env.folder)
    for name in ("actions.json", "summary.json", "events.json"):
        assert (env.folder/name).read_bytes() == (copy/name).read_bytes()
