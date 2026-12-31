"""Single-writer SUMO sessions with bounded latest-state notifications."""
import asyncio
from contextlib import suppress
import json
import logging
from pathlib import Path
from time import monotonic
from uuid import uuid4

import sumolib

from entropy.controllers.dqn import DQN
from entropy.simulation.chaos import routes
from entropy.experiment import Episode, prepare_episode

FINAL = {"completed", "stopped", "failed"}


class Conflict(Exception):
    """The requested command does not apply to the current state."""


def geometry_for(net: sumolib.net.Net, osm: bool = False) -> dict:
    return {
        "roads": {} if osm else routes(net),
        "osm": osm,
        **({"paths": [lane.getShape(includeJunctions=True) for edge in net.getEdges()
                      for lane in edge.getLanes()]} if osm else {}),
        "lanes": {lane.getID(): lane.getShape() for edge in net.getEdges()
                  for lane in edge.getLanes()},
        "junctions": {tls.getID(): net.getNode(tls.getID()).getCoord()
                      for tls in net.getTrafficLights()},
    }


def open_episode(cfg: dict, scenario: str, policy: str, model: Path | None,
                 source: Path | None) -> tuple[Episode, dict, dict]:
    ep = prepare_episode(cfg, scenario, policy=policy, model=model, source=source)
    net = sumolib.net.readNet(str(ep.env.folder/"grid.net.xml"))
    geometry = geometry_for(net, "osm" in ep.env.cfg)
    manifest = json.loads((ep.env.folder/"manifest.json").read_text())
    ep.env.__enter__()
    try:
        tls = ep.env.conn.trafficlight
        geometry["controlled_lanes"] = {k: tls.getControlledLanes(k) for k in tls.getIDList()}
        initial = dict(time=0., signals={k: tls.getRedYellowGreenState(k) for k in tls.getIDList()},
                       vehicles={}, lanes={k: dict(count=0, queue=0) for k in geometry["lanes"]},
                       departed=[], arrived=[], teleports=[])
        return ep, dict(**geometry, hashes=manifest["hashes"]), initial
    except BaseException:
        ep.env.close()
        raise


class Session:
    def __init__(self, episode: Episode, geometry: dict, initial: dict,
                 scenario: str, speed: float, export_lock: asyncio.Lock):
        self.id = uuid4().hex
        self.episode = episode
        self.geometry = geometry
        self.speed = speed
        self.status = "paused"
        self.lock = asyncio.Lock()
        self.export_lock = export_lock
        self.changed = asyncio.Event()
        self.listeners: set[asyncio.Event] = set()
        self.controls = [dict(action="create", time_s=0, speed=speed)]
        self.sequence = 0
        self.summary = None
        self.error = None
        cfg = episode.env.cfg
        self.meta = dict(id=self.id, controller=episode.env.controller.name,
                         scenario=scenario, seed=cfg["seed"], step_s=cfg["step_s"],
                         duration_s=cfg["duration_s"], planned=episode.metrics.planned,
                         run=episode.env.folder.name)
        self.frame = dict(**initial, metrics=None, decision=None)
        self.driver = asyncio.create_task(self._drive())

    def info(self) -> dict:
        return dict(**self.meta, status=self.status, sequence=self.sequence,
                    time_s=self.frame["time"], speed=self.speed, error=self.error)

    def snapshot(self) -> dict:
        return dict(**self.info(), frame=self.frame, summary=self.summary)

    def _publish(self) -> None:
        self.sequence += 1
        for listener in self.listeners:
            listener.set()

    async def _finish(self, status: str) -> None:
        try:
            await asyncio.to_thread(self.episode.env.close)
            if self.episode.metrics.rows:
                # Matplotlib's shared font and rendering state needs serialization.
                async with self.export_lock:
                    await asyncio.to_thread(self.episode.export)
                self.summary = self.episode.metrics.summary()
            record = dict(session=self.id, status=status, controls=self.controls)
            await asyncio.to_thread((self.episode.env.folder/"session.json").write_text,
                                    json.dumps(record, indent=2))
        except Exception:
            logging.exception("Failed to finalize session %s", self.id)
            self.error = "SUMO shutdown or export failed"
            status = "failed"
        self.status = status
        self.changed.set()

    async def _advance(self) -> None:
        try:
            obs = await asyncio.to_thread(self.episode.step)
            policy = self.episode.env.controller
            decision = None
            if isinstance(policy, DQN):
                when, rules = policy.actions[-1]
                decision = dict(time_s=when, rules=rules)
                if policy.name == "marl":
                    decision["agents"] = policy.details
            self.meta["planned"] = self.episode.metrics.planned
            self.frame = dict(**obs, metrics=self.episode.metrics.rows[-1], decision=decision)
            if obs["time"] >= self.meta["duration_s"]:
                await self._finish("completed")
        except Exception:
            logging.exception("Simulation failed in %s", self.id)
            self.error = "Simulation step failed"
            await self._finish("failed")
        self._publish()

    async def command(self, action: str, speed: float | None = None) -> dict:
        """Acknowledge pause only after any in-flight TraCI step has finished."""
        async with self.lock:
            if self.status in FINAL:
                raise Conflict("Session has ended")
            allowed = {"paused": ("step", "resume", "speed", "stop"),
                       "running": ("pause", "speed", "stop")}
            if action not in allowed[self.status]:
                raise Conflict(f"Cannot {action} while {self.status}")
            self.controls.append(dict(action=action, time_s=self.frame["time"],
                                      speed=speed if speed is not None else self.speed))
            if action == "step":
                await self._advance()
                return self.snapshot()
            if action == "resume":
                self.status = "running"
            elif action == "pause":
                self.status = "paused"
            elif action == "speed" and speed is not None:
                self.speed = speed
            elif action == "stop":
                await self._finish("stopped")
            else:
                raise Conflict(f"Cannot {action} while {self.status}")
            self.changed.set()
            self._publish()
            return self.snapshot()

    async def _drive(self) -> None:
        while self.status not in FINAL:
            async with self.lock:
                self.changed.clear()
                if self.status in FINAL:
                    return
                delay = None
                if self.status == "running":
                    start = monotonic()
                    await self._advance()
                    delay = max(0., self.meta["step_s"]/self.speed - (monotonic()-start))
            if self.status not in FINAL:
                with suppress(TimeoutError):
                    await asyncio.wait_for(self.changed.wait(), timeout=delay)

    async def shutdown(self) -> None:
        with suppress(Conflict):
            await self.command("stop")
        await self.driver
