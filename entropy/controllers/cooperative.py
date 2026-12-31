"""Parameter-sharing independent Q-learning with one-hop messages."""
import numpy as np
from traci.connection import Connection

from .dqn import DQN, ACTIONS, FEATURES, forward


class Cooperative(DQN):
    name = "marl"

    def reset(self, connection: Connection) -> None:
        super().reset(connection)
        self.received = {}
        self.details = {}
        self.keys = sorted(self.incoming)
        owner = {lane: i for i, key in enumerate(self.keys) for lane in self.incoming[key]}
        # A controlled outgoing lane becomes an incoming lane at the next TLS.
        edges = []
        for i, key in enumerate(self.keys):
            links = connection.trafficlight.getControlledLinks(key)
            adjacent = {owner[link[1]] for group in links for link in group if link[1] in owner}
            edges.append(sorted(adjacent - {i}))
        self.neighbors = edges
        self.state = np.zeros((len(self.keys), FEATURES + 2))
        self.rules = dict.fromkeys(self.keys, 0)

    def exchange(self, values: np.ndarray) -> np.ndarray:
        """Synchronous mean of immediate neighbors' payloads in stable TLS order."""
        return np.array([values[ids].mean(axis=0) if ids else np.zeros_like(values[i])
                         for i, ids in enumerate(self.neighbors)])

    def deliver(self, time: float, seed: int, loss: int) -> None:
        """Sample directed links independently without touching traffic or policy RNG."""
        rng = np.random.default_rng([seed, round(time * 1000)]) if loss else None
        self.received = {
            key: [j for j in ids if rng is None or rng.random() >= loss / 100]
            for key, ids in zip(self.keys, self.neighbors)
        }

    def observe(self, obs: dict) -> np.ndarray:
        features = self.local_features(obs)
        local = np.asarray([features[k] for k in self.keys])
        # Communicate incoming volume and total queue, normalized by ten.
        payload = np.column_stack((local[:, 0], local[:, 2]/2 + local[:, 3]))
        if self.received:
            means = [payload[ids].mean(axis=0) if ids else np.zeros(2)
                     for ids in (self.received[k] for k in self.keys)]
        else:
            means = self.exchange(payload)
        self.state = np.column_stack((local, means))
        return self.state

    def decide(self, time: float, *, rng: np.random.Generator | None = None,
               epsilon: float = 0.) -> None:
        scores = forward(self.weights, self.state)[2]
        choices = scores.argmax(axis=1)
        if getattr(self, "received", None):
            self.details = {}
            for i, key in enumerate(self.keys):
                ids = self.received[key]
                row = self.state[i]
                self.details[key] = dict(
                    scores=scores[i].tolist(), proposed=int(choices[i]), fallback=not ids,
                    received=[self.keys[j] for j in ids],
                    missing=[self.keys[j] for j in self.neighbors[i] if j not in ids],
                    active=round(row[1]*5), halted=round(row[2]*5), opposing=round(row[3]*10),
                    neighbor_volume=float(row[-2]*10) if ids else None,
                    neighbor_queue=float(row[-1]*10) if ids else None)
                if not ids:
                    choices[i] = 0  # Local gap-out. Normal green bounds and clearance still apply.
        if rng is not None:
            explore = rng.random(len(choices)) < epsilon
            choices[explore] = rng.integers(ACTIONS, size=explore.sum())
        self.rules = dict(zip(self.keys, choices.tolist()))
        self.actions.append((time, self.rules))

    def should_release(self, key: str, served: set[str], counts: dict) -> bool:
        return self.apply_rule(self.rules[key], served, self.incoming[key], counts)

    def queues(self, obs: dict) -> np.ndarray:
        return np.array([sum(obs["lanes"][l]["queue"] for l in self.incoming[k])
                         for k in self.keys], dtype=float)

    def rewards(self, waiting: np.ndarray, arrivals: int) -> np.ndarray:
        """Credit team arrivals equally and penalize local and adjacent delay."""
        return arrivals/len(self.keys) - (.7*waiting + .3*self.exchange(waiting))/10
