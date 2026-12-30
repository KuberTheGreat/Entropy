import numpy as np
import pytest
from traci import constants as tc

from entropy.controllers.dqn import DQN, FEATURES, read_model
from entropy.training import Learner


def test_terminal_reward_and_target_sync():
    learner = Learner(3)
    state = np.ones(FEATURES)
    for w in learner.weights:
        w.fill(0)
    learner.target[-1].fill(99)
    learner.buffer.extend([(state, 1, 1., state, True)] * 64)
    assert learner.update() == pytest.approx(.5)
    assert learner.weights[-1][1] > 0
    assert learner.target[-1][1] == 99
    learner.updates = 199
    learner.update()
    assert np.array_equal(learner.target[-1], learner.weights[-1])


def test_action_rules():
    agent = DQN(dict(adaptive=dict(min_green_s=6, max_green_s=25), step_s=1), Learner(7).weights)
    counts = {k: {tc.LAST_STEP_VEHICLE_NUMBER: n, tc.LAST_STEP_VEHICLE_HALTING_NUMBER: q}
              for k, n, q in [("a", 2, 0), ("b", 1, 1)]}
    for action, expected in enumerate([False, True, False]):
        agent.action = action
        assert agent.release({"a"}, list(counts), counts) == expected
    counts["b"][tc.LAST_STEP_VEHICLE_HALTING_NUMBER] = 3
    assert agent.release({"a"}, list(counts), counts)


def test_bad_checkpoint(tmp_path):
    path = tmp_path/"dqn.npz"
    np.savez(path, format=3)
    with pytest.raises(ValueError, match="checkpoint"):
        read_model(path)
