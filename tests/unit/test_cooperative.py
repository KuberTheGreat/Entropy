from pathlib import Path

import numpy as np

from entropy.controllers.cooperative import Cooperative
from entropy.training import Learner
from entropy.utils.config import load


def test_one_hop_exchange_and_reward():
    team = Cooperative(load(Path("configs/default.yaml")), Learner(5, True).weights)
    team.keys = ["A", "B", "C"]
    team.neighbors = [[1], [0, 2], [1]]
    waiting = np.array([10., 0., 0.])
    np.testing.assert_allclose(team.exchange(waiting), [0., 5., 0.])
    np.testing.assert_allclose(team.rewards(waiting, 3), [.3, .85, 1.])


def test_agent_decisions_use_distinct_observations():
    weights = [np.zeros_like(w) for w in Learner(5, True).weights]
    weights[0][-1, 0] = weights[2][0, 0] = weights[4][0, 2] = 1.
    team = Cooperative(load(Path("configs/default.yaml")), weights)
    team.keys = ["A", "B"]
    team.actions = []
    team.state = np.zeros((2, 10))
    team.state[1, -1] = .25
    team.decide(3)
    assert team.rules == {"A": 0, "B": 2}
