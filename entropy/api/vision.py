"""Static Vision assets and a lockstep pair of real simulation sessions."""
import asyncio
from contextlib import suppress
import json
import logging
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING, Awaitable, TypeVar

from aiohttp import web, WSMsgType

if TYPE_CHECKING:
    from . import Service

from entropy.utils.config import load
from entropy.simulation.network import generate
from entropy.simulation.chaos import Chaos
from .session import FINAL, Session, geometry_for, open_episode

ASSETS = Path(__file__).resolve().parent.parent/"vision"


def preview(cfg: dict) -> dict:
    """Generate the configured road geometry without starting any SUMO process."""
    with TemporaryDirectory() as temp:
        return geometry_for(generate(cfg, Path(temp)/"preview.net.xml"), "osm" in cfg)


T = TypeVar("T")


async def finish_operation(operation: Awaitable[T]) -> T:
    """A disconnected request must not interrupt SUMO startup, stepping or shutdown."""
    task = asyncio.ensure_future(operation)
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        await task
        raise


def install(app: web.Application, service: "Service") -> None:
    async def asset(request: web.Request) -> web.FileResponse:
        name = request.match_info.get("file", "index.html")
        if name not in {"index.html", "vision.css", "app.js", "city.js", "mark.svg"}:
            raise web.HTTPNotFound()
        return web.FileResponse(ASSETS/name, headers={"Cache-Control": "no-cache",
            "Content-Security-Policy": "default-src 'self'; connect-src 'self' ws://127.0.0.1:* ws://localhost:*; frame-ancestors 'none'"})

    def preset(name: str) -> dict:
        if name == "default":
            return service.cfg
        if name == "berkeley":
            return dict(service.cfg, osm=load(Path("configs/berkeley.yaml"))["osm"])
        raise ValueError("Unknown network preset")

    cache = {}
    preview_lock = asyncio.Lock()

    async def config(request: web.Request) -> web.Response:
        name = request.query.get("network", "default")
        try:
            cfg = preset(name)
        except ValueError as exc:
            raise web.HTTPBadRequest(text=str(exc)) from exc
        async with preview_lock:
            if name not in cache:
                cache[name] = await asyncio.to_thread(preview, cfg)
        return web.json_response({"geometry": cache[name], **{k: service.cfg[k] for k in
                                  ("seed", "duration_s", "step_s", "vehicles_per_hour")}})

    async def compare(request: web.Request) -> web.WebSocketResponse:
        ws = web.WebSocketResponse(heartbeat=20, max_msg_size=2048)
        await ws.prepare(request)
        service.sockets.add(ws)
        pair = []
        try:
            spec = await ws.receive_json(timeout=15)
            cfg = preset(spec.pop("network", "default")) if isinstance(spec, dict) else service.cfg
            if not isinstance(spec, dict) or set(spec) != {"controllers", "scenario", "seed"}:
                raise ValueError("Supply controllers, scenario and seed")
            policies, scenario, seed = spec["controllers"], spec["scenario"], spec["seed"]
            if (not isinstance(policies, list) or len(policies) != 2 or policies[0] == policies[1]
                    or any(p not in ("fixed_time", "adaptive", "dqn", "marl") for p in policies)):
                raise ValueError("Choose two different controllers")
            if any(p in service.models and service.models[p] is None for p in policies):
                raise ValueError("The selected checkpoint is unavailable")
            if (not isinstance(scenario, str) or scenario not in service.cfg["vehicles_per_hour"]
                    or type(seed) is not int or not 0 <= seed < 2**31):
                raise ValueError("Invalid demand or seed")

            async def create_pair() -> None:
                async with service.creation:
                    if not service.available(2):
                        raise ValueError("Two free simulation slots are required. Close another run first.")
                    source = None
                    for policy in policies:
                        args = await asyncio.to_thread(open_episode, dict(cfg, seed=seed),
                                                       scenario, policy, service.models.get(policy), source)
                        session = Session(*args, scenario, 1., service.exports)
                        session.episode.env.chaos = Chaos(session.geometry["roads"], cfg)
                        pair.append(session)
                        service.register(session)
                        service.paired.add(session.id)
                        source = session.episode.env.folder

            await finish_operation(create_pair())
            if pair[0].geometry != pair[1].geometry:
                raise ValueError("Traffic inputs do not match")
            await ws.send_json(dict(type="ready", network=pair[0].geometry,
                                    states=[s.snapshot() for s in pair]))
            async for msg in ws:
                if msg.type != WSMsgType.TEXT or msg.data == "stop":
                    break
                if msg.data != "step":
                    # Validate both sides before either one advances. Event errors
                    # are recoverable and never consume a simulation interval.
                    try:
                        command = json.loads(msg.data)
                        if not isinstance(command, dict) or set(command) != {"event"}:
                            raise ValueError("Expected an event, step or stop")
                        for session in pair:
                            session.episode.env.chaos.validate(command["event"])
                        if command["event"]["kind"] == "loss" and not any(
                                session.episode.env.controller.name == "marl" for session in pair):
                            raise ValueError("Select cooperative MARL to simulate message loss")
                    except ValueError as exc:
                        await ws.send_json(dict(type="rejected", error=str(exc)))
                        continue
                    for session in pair:
                        session.episode.env.chaos.pending.append(command["event"])
                states = await finish_operation(asyncio.gather(*(s.command("step") for s in pair)))
                if any(s["status"] == "failed" for s in states) or states[0]["time_s"] != states[1]["time_s"]:
                    raise ValueError("Simulation failed or clocks diverged. Check the server log.")
                result = dict(type="frame", states=states)
                if msg.data != "step":
                    result["event"] = pair[0].episode.env.chaos.events[-1]
                await ws.send_json(result)
                if all(s["status"] in FINAL for s in states):
                    break
        except (ConnectionError, TimeoutError):
            pass
        except Exception as exc:
            logging.warning("Comparison ended: %s", exc)
            with suppress(ConnectionError):
                await ws.send_json({"error": str(exc) if type(exc) is ValueError else "Comparison unavailable. Check SUMO and the server log."})
        finally:
            async def cleanup() -> None:
                await asyncio.gather(*(s.shutdown() for s in pair))
                for session in pair:
                    service.paired.discard(session.id)
                service.sockets.discard(ws)
                await ws.close()

            await finish_operation(cleanup())
        return ws

    app.add_routes([web.get("/", asset), web.get("/vision/{file}", asset),
                    web.get("/api/v1/vision", config), web.get("/api/v1/compare", compare)])
