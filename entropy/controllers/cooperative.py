"""Parameter-sharing independent Q-learning with one-hop messages."""
import numpy as np
from traci.connection import Connection

from .dqn import DQN, ACTIONS, FEATURES, forward


class Cooperative(DQN):
    name = "marl"

    def reset(self, connection: Connection) -> None:
        super().reset(connection)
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

    def observe(self, obs: dict) -> np.ndarray:
        features = self.local_features(obs)
        local = np.asarray([features[k] for k in self.keys])
        # Communicate incoming volume and total queue, normalized by ten.
        payload = np.column_stack((local[:, 0], local[:, 2]/2 + local[:, 3]))
        self.state = np.column_stack((local, self.exchange(payload)))
        return self.state

    def decide(self, time: float, *, rng: np.random.Generator | None = None,
               epsilon: float = 0.) -> None:
        choices = forward(self.weights, self.state)[2].argmax(axis=1)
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
