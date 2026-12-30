"""CPU DQN with uniform replay, a frozen target network and Adam."""
from collections import deque
import csv
from pathlib import Path

import numpy as np

from entropy import replay
from entropy.controllers.dqn import DQN, INTERVAL, shapes, ACTIONS, forward
from entropy.experiment import stamp
from entropy.simulation.environment import Environment
from entropy.utils.logging import event


class Learner:
    def __init__(self, seed: int, cooperative: bool = False):
        self.rng = np.random.default_rng(seed)
        self.weights = [self.rng.normal(0, np.sqrt(2/shape[0]), shape)
                        if len(shape) == 2 else np.zeros(shape) for shape in shapes(cooperative)]
        self.target = [w.copy() for w in self.weights]
        self.m = [np.zeros_like(w) for w in self.weights]
        self.v = [np.zeros_like(w) for w in self.weights]
        self.buffer = deque(maxlen=10000)
        self.updates = 0

    def update(self) -> float:
        batch = [self.buffer[i] for i in self.rng.choice(len(self.buffer), 64, replace=False)]
        x, actions, rewards, nxt, done = map(np.asarray, zip(*batch))
        target = rewards + .95 * (~done) * forward(self.target, nxt)[2].max(axis=1)
        a, b, q = forward(self.weights, x)
        index = (np.arange(len(batch)), actions)
        error = q[index] - target
        # Huber loss has bounded derivative for severe congestion spikes.
        dq = np.zeros_like(q)
        dq[index] = np.clip(error, -1, 1) / len(batch)
        db = (dq @ self.weights[4].T) * (b > 0)
        da = (db @ self.weights[2].T) * (a > 0)
        grads = [x.T @ da, da.sum(0), a.T @ db, db.sum(0), b.T @ dq, dq.sum(0)]
        self.updates += 1
        for i, grad in enumerate(grads):
            self.m[i] = .9*self.m[i] + .1*grad
            self.v[i] = .999*self.v[i] + .001*grad**2
            moment = self.m[i] / (1-.9**self.updates)
            variance = self.v[i] / (1-.999**self.updates)
            self.weights[i] -= .001 * moment / (np.sqrt(variance) + 1e-8)
        if self.updates % 200 == 0:
            self.target = [w.copy() for w in self.weights]
        return float(np.where(abs(error) < 1, error**2/2, abs(error)-.5).mean())


def train(cfg: dict, episodes: int = 30, seed: int = 1001) -> Path:
    if episodes < 1 or not 0 <= seed <= 2**31-episodes:
        raise ValueError("Require positive episodes and valid consecutive SUMO seeds")
    if episodes * ((cfg["duration_s"] + INTERVAL - 1)//INTERVAL) < 64:
        raise ValueError("Increase episodes or duration to collect at least 64 transitions")
    learner = Learner(seed)
    root = Path(cfg["output_dir"]) / f"train_{stamp()}"
    root.mkdir(parents=True)
    seeds = list(range(seed, seed+episodes))
    event("training", folder=root, episodes=episodes, seed=seed)
    with (root/"training.csv").open("w", newline="") as file:
        log = csv.writer(file)
        log.writerow(["seed", "scenario", "epsilon", "return", "mean_loss", "updates", "a0", "a1", "a2"])
        for i, traffic_seed in enumerate(seeds):
            case = dict(cfg, seed=traffic_seed)
            scenario = ("low", "normal", "rush-hour")[i % 3]
            folder = root/str(traffic_seed)
            replay.prepare(folder, case, scenario)
            agent = DQN(case, learner.weights)
            epsilon = max(.05, 1 - i / (.8*episodes))
            losses = []
            total = 0.
            with Environment(case, folder, agent) as env:
                while not env.done:
                    state = agent.state
                    random_action = int(learner.rng.integers(ACTIONS)) if learner.rng.random() < epsilon else None
                    agent.decide(env.time, random_action)
                    reward = 0.
                    for _ in range(round(INTERVAL/agent.dt)):
                        obs = env.step()
                        halted = sum(l["queue"] for l in obs["lanes"].values())
                        reward += (len(obs["arrived"]) - halted*agent.dt/30)
                        if env.done:
                            break
                    total += reward
                    learner.buffer.append((state, agent.action, reward, agent.observe(obs), env.done))
                    if len(learner.buffer) >= 64:
                        losses.append(learner.update())
            counts = np.bincount([a for _, a in agent.actions], minlength=ACTIONS)
            log.writerow([traffic_seed, scenario, epsilon, total,
                          np.mean(losses) if losses else "", learner.updates, *counts])
            file.flush()
            event("episode", seed=traffic_seed, updates=learner.updates, reward=total)
    np.savez(root/"dqn.npz", format=1, seeds=seeds,
             **{f"w{i}": w for i, w in enumerate(learner.weights)})
    return root


def train_marl(cfg: dict, episodes: int = 30, seed: int = 1001) -> Path:
    """Train all intersections together, retaining a transition per local agent."""
    from entropy.controllers.cooperative import Cooperative

    if episodes < 1 or not 0 <= seed <= 2**31-episodes:
        raise ValueError("Require positive episodes and valid consecutive SUMO seeds")
    size = cfg["grid"]["rows"] * cfg["grid"]["columns"]
    if episodes * size * ((cfg["duration_s"] + INTERVAL - 1)//INTERVAL) < 64:
        raise ValueError("Need at least 64 local transitions")
    learner = Learner(seed, cooperative=True)
    root = Path(cfg["output_dir"]) / f"marl_{stamp()}"
    root.mkdir(parents=True)
    seeds = list(range(seed, seed+episodes))
    event("training_marl", folder=root, episodes=episodes, seed=seed)
    with (root/"training.csv").open("w", newline="") as file:
        log = csv.writer(file)
        log.writerow(["seed", "scenario", "epsilon", "team_return", "mean_loss", "updates", "a0", "a1", "a2"])
        for i, traffic_seed in enumerate(seeds):
            case = dict(cfg, seed=traffic_seed)
            scenario = ("low", "normal", "rush-hour")[i % 3]
            folder = root/str(traffic_seed)
            replay.prepare(folder, case, scenario)
            team = Cooperative(case, learner.weights)
            epsilon = max(.05, 1 - i/(.8*episodes))
            losses = []
            total = 0.
            with Environment(case, folder, team) as env:
                while not env.done:
                    state = team.state
                    team.decide(env.time, rng=learner.rng, epsilon=epsilon)
                    waiting = np.zeros(size)
                    arrivals = 0
                    for _ in range(round(INTERVAL/team.dt)):
                        obs = env.step()
                        waiting += team.queues(obs)*team.dt
                        arrivals += len(obs["arrived"])
                        if env.done:
                            break
                    rewards = team.rewards(waiting, arrivals)
                    total += rewards.sum()
                    nxt = team.observe(obs)
                    done = env.done
                    for j, key in enumerate(team.keys):
                        learner.buffer.append((state[j], team.rules[key], rewards[j], nxt[j], done))
                    if len(learner.buffer) >= 64:
                        losses.append(learner.update())
            counts = np.bincount([v for _, rules in team.actions for v in rules.values()], minlength=ACTIONS)
            log.writerow([traffic_seed, scenario, epsilon, total, np.mean(losses) if losses else "",
                          learner.updates, *counts])
            file.flush()
            event("episode", seed=traffic_seed, updates=learner.updates, reward=total)
    np.savez(root/"marl.npz", format=2, seeds=seeds,
             **{f"w{i}": w for i, w in enumerate(learner.weights)})
    return root
