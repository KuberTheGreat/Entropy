"""A single grid-wide action selects a green release rule every three seconds."""
from pathlib import Path

import numpy as np
from traci import constants as tc
from traci.connection import Connection

from .adaptive import Adaptive

INTERVAL = 3
FEATURES = 8
ACTIONS = 3
SHAPES = [(FEATURES, 32), (32,), (32, 16), (16,), (16, ACTIONS), (ACTIONS,)]


def forward(weights: list[np.ndarray], x: np.ndarray) -> tuple:
    first = np.maximum(0, x @ weights[0] + weights[1])
    second = np.maximum(0, first @ weights[2] + weights[3])
    return first, second, second @ weights[4] + weights[5]


def shapes(cooperative: bool) -> list[tuple]:
    return [(FEATURES + 2, 32), *SHAPES[1:]] if cooperative else SHAPES


def read_model(path: Path, cooperative: bool = False) -> tuple[list[np.ndarray], list[int]]:
    with np.load(path, allow_pickle=False) as data:
        if not {"format", "seeds", *(f"w{i}" for i in range(6))} <= set(data.files) or data["format"].item() != (2 if cooperative else 1):
            raise ValueError("Invalid checkpoint or wrong controller type")
        weights = [data[f"w{i}"] for i in range(6)]
        if any(w.shape != shape or not np.isfinite(w).all() for w, shape in zip(weights, shapes(cooperative))):
            raise ValueError("Invalid DQN network weights")
        return weights, data["seeds"].tolist()


class DQN(Adaptive):
    name = "dqn"

    def __init__(self, cfg: dict, weights: list[np.ndarray]):
        super().__init__(**cfg["adaptive"], step_s=cfg["step_s"])
        self.weights = weights

    def reset(self, connection: Connection) -> None:
        super().reset(connection)
        self.action = 0
        self.actions = []
        self.state = np.zeros(FEATURES)

    def local_features(self, obs: dict) -> dict[str, list]:
        features = {}
        for key, state in obs["signals"].items():
            served = {l for l, light in zip(self.lanes[key], state) if light == "G"}
            lanes = obs["lanes"]
            active = sum(lanes[l]["count"] for l in served)
            queued = sum(lanes[l]["queue"] for l in served)
            other = sum(lanes[l]["queue"] for l in self.incoming[key] if l not in served)
            total = sum(lanes[l]["count"] for l in self.incoming[key])
            age = (self.elapsed[key] + self.dt) if served else 0
            features[key] = [total/10, active/5, queued/5, other/10, age/self.maximum,
                             age >= self.minimum, active > 0 and other > 0, bool(served)]
        return features

    def observe(self, obs: dict) -> np.ndarray:
        """Pool demand on served and opposing approaches over all junctions."""
        self.state = np.mean(list(self.local_features(obs).values()), axis=0)
        return self.state

    def decide(self, time: float, action: int | None = None) -> None:
        if action is None:
            action = int(np.argmax(forward(self.weights, self.state)[2]))
        self.action = action
        self.actions.append((time, action))

    def release(self, served: set[str], incoming: list[str], counts: dict) -> bool:
        return self.apply_rule(self.action, served, incoming, counts)

    @staticmethod
    def apply_rule(action: int, served: set[str], incoming: list[str], counts: dict) -> bool:
        active = sum(counts[l][tc.LAST_STEP_VEHICLE_NUMBER] for l in served)
        if not active or action == 0:
            return not active
        halted = tc.LAST_STEP_VEHICLE_HALTING_NUMBER
        competing = sum(counts[l][halted] for l in incoming if l not in served)
        if action == 1:
            return competing > 0 and not any(counts[l][halted] for l in served)
        return competing > active
