from pathlib import Path

import pytest
import yaml

from entropy.metrics.collector import Collector
from entropy.utils.config import load


def test_defaults():
    cfg = load(Path("configs/default.yaml"), 7)
    assert cfg["seed"] == 7
    assert cfg["grid"]["spacing_m"] == 200


@pytest.mark.parametrize("key,value", [("step_s", .3), ("duration_s", False),
                                       ("seed", -1), ("output_dir", "")])
def test_invalid(tmp_path, key, value):
    cfg = load(Path("configs/default.yaml"))
    cfg[key] = value
    path = tmp_path / "invalid.yaml"
    path.write_text(yaml.safe_dump(cfg))
    with pytest.raises(ValueError, match=key):
        load(path)


def test_unsafe_yellow(tmp_path):
    cfg = load(Path("configs/default.yaml"))
    cfg["signal"]["yellow_s"] = 3
    path = tmp_path / "unsafe.yaml"
    path.write_text(yaml.safe_dump(cfg))
    with pytest.raises(ValueError, match="yellow_s"):
        load(path)


def test_half_second_accounting():
    m = Collector(3, .5)
    obs = dict(time=.5, vehicles={"a": dict(speed=0, co2=10, waiting=50)},
               departed=["a"], arrived=[], lanes={"x": dict(queue=1)}, teleports=[])
    m.record(obs)
    assert m.summary()["mean_completed_trip_s"] is None
    m.record(dict(obs, time=1, departed=["b"], arrived=["a"],
                  vehicles={"b": dict(speed=4, co2=2)}, lanes={"x": dict(queue=0)}))
    s = m.summary()
    assert s["mean_completed_trip_s"] == s["waiting_vehicle_s"] == .5
    assert s["co2_mg"] == 6 and s["mean_speed_mps"] == 2
    assert s["incomplete"] == 2 and s["not_departed"] == s["in_flight"] == 1
    assert s["mean_queue_vehicles"] == .5
