from pathlib import Path

import pytest
import yaml

from entropy.benchmark import aggregate, benchmark, METRICS
from entropy.utils.config import load


def test_pairwise_stats():
    def row(value):
        return dict.fromkeys(METRICS, value)
    stats = aggregate([(row(1), row(3)), (row(2), row(6)), (row(None), row(9))])
    assert stats["arrived"] == dict(n=2, fixed_time=1.5, adaptive=4.5, delta=3,
                                    delta_sd=pytest.approx(2**.5))


@pytest.mark.parametrize("seeds", [[1], [1, 1], [-1, 2]])
def test_invalid_seeds(seeds):
    with pytest.raises(ValueError, match="distinct seeds"):
        benchmark({}, ["low"], seeds)


def test_invalid_bounds(tmp_path):
    cfg = load(Path("configs/default.yaml"))
    cfg["adaptive"]["min_green_s"] = 26
    path = tmp_path/"bad.yaml"
    path.write_text(yaml.safe_dump(cfg))
    with pytest.raises(ValueError, match="min_green_s"):
        load(path)


def test_terminal_holds_final_frame(monkeypatch):
    from unittest.mock import Mock
    from entropy.simulation.environment import Environment
    env = Environment({}, Path("."), Mock(), gui=True)
    env.process = Mock()
    env.process.poll.return_value = None
    terminal = Mock()
    terminal.isatty.return_value = True
    monkeypatch.setattr("sys.stdin", terminal)
    ready = Mock(side_effect=[([], [], []), ([terminal], [], [])])
    monkeypatch.setattr("select.select", ready)
    env.hold()
    assert ready.call_count == 2
    terminal.readline.assert_called_once()
    env.process.kill.assert_not_called()
