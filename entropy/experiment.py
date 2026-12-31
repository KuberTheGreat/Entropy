"""Run a fresh or replayed episode with a chosen policy."""
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from hashlib import sha256
from shutil import copyfile
import os
from pathlib import Path

import sumolib
import yaml

from entropy import replay
from entropy.controllers.dqn import DQN, INTERVAL, read_model
from entropy.controllers.cooperative import Cooperative
from entropy.controllers.fixed_time import FixedTime
from entropy.controllers.adaptive import Adaptive
from entropy.metrics.collector import Collector
from entropy.simulation.environment import Environment
from entropy.simulation.chaos import Chaos, routes
from entropy.utils.logging import event


def stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")


@dataclass
class Episode:
    """Shared CLI and API decision cadence, observations and output recording."""
    env: Environment
    metrics: Collector
    obs: dict | None = None
    schedule: list[dict] | None = None

    def step(self) -> dict:
        if self.schedule:
            now = self.obs["time"] if self.obs else 0.
            while self.schedule and self.schedule[0]["time_s"] <= now:
                item = self.schedule.pop(0)
                if item.pop("time_s") != now:
                    raise ValueError("Event time is not aligned to a simulation step")
                self.env.chaos.pending.append(item)
        controller = self.env.controller
        if isinstance(controller, DQN) and len(self.metrics.rows) % round(INTERVAL/controller.dt) == 0:
            if isinstance(controller, Cooperative):
                chaos = self.env.chaos
                loss = chaos.fault["percent"] if chaos and chaos.fault else 0
                # Network events take effect at this decision, before TraCI interventions.
                for request in chaos.pending if chaos else ():
                    if request["kind"] == "loss":
                        loss = request["percent"]
                    elif request["kind"] == "clear":
                        loss = 0
                controller.deliver(self.env.time, self.env.cfg["seed"], loss)
            if self.obs is not None:
                controller.observe(self.obs)
            controller.decide(self.env.time)
        injected = self.env.chaos.injected if self.env.chaos else 0
        self.obs = self.env.step()
        if self.env.chaos:
            self.metrics.planned += self.env.chaos.injected - injected
        self.metrics.record(self.obs)
        return self.obs

    def export(self) -> None:
        folder = self.env.folder
        if isinstance(self.env.controller, DQN):
            (folder/"actions.json").write_text(json.dumps(self.env.controller.actions))
        if self.env.chaos and self.env.chaos.events:
            self.env.chaos.export(folder)
        if self.metrics.rows:
            self.metrics.export(folder)


def prepare_episode(cfg: dict, scenario: str, gui: bool = False, *, policy: str = "fixed_time",
        source: Path | None = None, destination: Path | None = None,
        delay: int = 200, model: Path | None = None) -> Episode:
    learned = policy in ("dqn", "marl")
    filename = f"{policy}.npz"
    if learned and model is None:
        if source is None or not (source/filename).is_file():
            raise ValueError(f"{policy} requires --model PATH/to/{filename} from entropy train")
        model = source/filename
        expected = yaml.safe_load((source/"run.yaml").read_text()).get("model_sha256")
        if sha256(model.read_bytes()).hexdigest() != expected:
            raise ValueError("Replay checkpoint checksum mismatch")
    folder = destination or Path(cfg["output_dir"]) / f"{stamp()}_{scenario}_{cfg['seed']}_{policy}"
    if source is None:
        replay.prepare(folder, cfg, scenario)
    else:
        cfg, scenario = replay.restore(source, folder)
    if learned:
        copyfile(model, folder/filename)
        weights, _ = read_model(folder/filename, cooperative=policy == "marl")
        controller = Cooperative(cfg, weights) if policy == "marl" else DQN(cfg, weights)
    elif policy == "adaptive":
        controller = Adaptive(**cfg["adaptive"], step_s=cfg["step_s"])
    elif policy == "fixed_time":
        controller = FixedTime()
    else:
        raise ValueError(f"Unknown controller {policy}")
    os.environ.setdefault("MPLCONFIGDIR", str(Path(cfg["output_dir"]).resolve() / ".mpl"))
    manifest = json.loads((folder/"manifest.json").read_text())
    metadata = dict(controller=controller.name, scenario=scenario, seed=cfg["seed"],
                    sumo=manifest["sumo"], gui=gui)
    if learned:
        metadata["model_sha256"] = sha256((folder/filename).read_bytes()).hexdigest()
    (folder / "run.yaml").write_text(yaml.safe_dump(metadata))
    metrics = Collector(replay.planned(folder), cfg["step_s"])
    event("started", folder=folder, planned=metrics.planned, controller=policy)
    episode = Episode(Environment(cfg, folder, controller, gui, delay), metrics)
    if source and (source/"events.json").is_file():
        episode.schedule = json.loads((source/"events.json").read_text())
        episode.env.chaos = Chaos({} if "osm" in cfg else routes(sumolib.net.readNet(str(folder/"grid.net.xml"))), cfg)
    return episode


def run(cfg: dict, scenario: str, gui: bool = False, *, policy: str = "fixed_time",
        source: Path | None = None, destination: Path | None = None,
        delay: int = 200, auto_close: bool = False, model: Path | None = None) -> Path:
    episode = prepare_episode(cfg, scenario, gui, policy=policy, source=source,
                              destination=destination, delay=delay, model=model)
    with episode.env as env:
        while not env.done:
            episode.step()
        episode.export()
        event("completed", folder=env.folder, **episode.metrics.summary())
        if gui and not auto_close:
            env.hold()
    return env.folder
