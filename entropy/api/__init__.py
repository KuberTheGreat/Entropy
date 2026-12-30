"""ENTROPY's loopback-only HTTP and WebSocket transport."""
import asyncio
from contextlib import suppress
import logging
from pathlib import Path

from aiohttp import web

from entropy.controllers.dqn import read_model
from .vision import install
from .session import Conflict, FINAL, Session, open_episode

POLICIES = ("fixed_time", "adaptive", "dqn", "marl")
LIMIT = 4


class Invalid(Exception):
    """Invalid request data."""


@web.middleware
async def errors(request: web.Request, handler) -> web.StreamResponse:
    try:
        host = request.host
        if host.split(":")[0] not in ("127.0.0.1", "localhost") or (
            request.headers.get("Origin") not in (None, f"http://{host}")
        ):
            return web.json_response({"error": "Local requests only"}, status=403)
        return await handler(request)
    except (Invalid, Conflict, web.HTTPException) as exc:
        code = 400 if isinstance(exc, Invalid) else 409 if isinstance(exc, Conflict) else exc.status
        return web.json_response({"error": str(exc)}, status=code)
    except Exception:
        logging.exception("API request failed")
        return web.json_response({"error": "Simulation service error"}, status=500)


async def body(request: web.Request, allowed: set[str]) -> dict:
    if request.content_type != "application/json":
        raise Invalid("Expected application/json")
    try:
        data = await request.json()
    except (ValueError, LookupError):
        raise Invalid("Malformed JSON") from None
    if not isinstance(data, dict) or set(data) - allowed:
        raise Invalid(f"Expected an object with fields from {sorted(allowed)}")
    return data


def speed_value(value: object) -> float:
    if type(value) not in (int, float) or not .1 <= value <= 100:
        raise Invalid("speed must be between 0.1 and 100")
    return float(value)


class Service:
    def __init__(self, cfg: dict, models: dict):
        self.cfg = cfg
        self.models = models
        self.sessions: dict[str, Session] = {}
        self.creation = asyncio.Lock()
        self.exports = asyncio.Lock()
        self.sockets: set[web.WebSocketResponse] = set()
        self.closing = False
        self.paired: set[str] = set()

    def available(self, count: int) -> bool:
        return not self.closing and sum(s.status not in FINAL for s in self.sessions.values()) + count <= LIMIT

    def register(self, session: Session) -> None:
        if len(self.sessions) >= 16:
            oldest = next(k for k, s in self.sessions.items() if s.status in FINAL)
            del self.sessions[oldest]
        self.sessions[session.id] = session

    def find(self, key: str) -> Session:
        if key not in self.sessions:
            raise web.HTTPNotFound(reason="Unknown session")
        return self.sessions[key]

    async def health(self, request: web.Request) -> web.Response:
        controllers = {p: p not in self.models or self.models[p] is not None for p in POLICIES}
        return web.json_response(dict(status="ok", controllers=controllers, active_limit=LIMIT,
                                      scenarios=list(self.cfg["vehicles_per_hour"])))

    async def listing(self, request: web.Request) -> web.Response:
        return web.json_response([s.info() for s in self.sessions.values()])

    async def create(self, request: web.Request) -> web.Response:
        data = await body(request, {"controller", "scenario", "seed", "speed", "replay"})
        original = None
        speed = speed_value(data.get("speed", 1))
        source = None
        scenario = data.get("scenario", "normal")
        seed = data.get("seed", self.cfg["seed"])
        if "replay" in data:
            if not isinstance(data["replay"], str) or {"scenario", "seed"} & data.keys():
                raise Invalid("Use a replay session ID without scenario or seed")
            original = self.find(data["replay"])
            source = original.episode.env.folder
            scenario, seed = original.meta["scenario"], original.meta["seed"]
        policy = data.get("controller", original.meta["controller"] if original else "fixed_time")
        if policy not in POLICIES:
            raise Invalid(f"Unknown controller. Choose from {POLICIES}")
        model = self.models.get(policy)
        if original and policy == original.meta["controller"]:
            # Same-policy replay verifies the source run's own checkpoint.
            model = None
        elif policy in self.models and model is None:
            raise Conflict(f"Start the server with --{policy}-model")
        if not isinstance(scenario, str) or scenario not in self.cfg["vehicles_per_hour"]:
            raise Invalid("Unknown scenario")
        if type(seed) is not int or not 0 <= seed < 2**31:
            raise Invalid("seed must be an integer in [0, 2147483647]")
        # Serialize port allocation and SUMO startup, not ongoing sessions.
        async with self.creation:
            if self.closing:
                raise web.HTTPServiceUnavailable()
            if not self.available(1):
                raise Conflict("Four sessions already active")
            args = await asyncio.to_thread(open_episode, dict(self.cfg, seed=seed),
                                           scenario, policy, model, source)
            session = Session(*args, scenario, speed, self.exports)
            self.register(session)
        return web.json_response(session.info(), status=201)

    async def get(self, request: web.Request) -> web.Response:
        session = self.find(request.match_info["id"])
        return web.json_response(session.geometry if request.path.endswith("/network")
                                 else session.snapshot())

    async def control(self, request: web.Request) -> web.Response:
        session = self.find(request.match_info["id"])
        if session.id in self.paired:
            raise Conflict("Controlled by Vision")
        data = await body(request, {"action", "speed"})
        action = data.get("action")
        if action not in ("resume", "pause", "step", "speed", "stop"):
            raise Invalid("Unknown action")
        if (action == "speed") != ("speed" in data):
            raise Invalid("Supply speed only with the speed action")
        speed = speed_value(data["speed"]) if action == "speed" else None
        return web.json_response(await session.command(action, speed))

    async def stream(self, request: web.Request) -> web.WebSocketResponse:
        session = self.find(request.match_info["id"])
        ws = web.WebSocketResponse(heartbeat=20, max_msg_size=1024)
        await ws.prepare(request)
        self.sockets.add(ws)
        changed = asyncio.Event()
        session.listeners.add(changed)
        changed.set()

        async def send() -> None:
            try:
                while True:
                    await changed.wait()
                    changed.clear()
                    state = session.snapshot()
                    await asyncio.wait_for(ws.send_json(state), timeout=5)
                    if state["status"] in FINAL:
                        break
            except (ConnectionError, TimeoutError):
                pass
            finally:
                await ws.close()

        writer = asyncio.create_task(send())
        try:
            async for _ in ws:
                await ws.close(code=1008, message=b"Read only")
        finally:
            session.listeners.discard(changed)
            self.sockets.discard(ws)
            writer.cancel()
            with suppress(asyncio.CancelledError):
                await writer
        return ws

    async def shutdown(self, app: web.Application) -> None:
        async with self.creation:
            self.closing = True
            await asyncio.gather(*(session.shutdown() for session in self.sessions.values()))
        await asyncio.gather(*(ws.close(code=1001) for ws in list(self.sockets)))


def create_app(cfg: dict, dqn_model: Path | None = None,
               marl_model: Path | None = None) -> web.Application:
    """Only the operator supplies filesystem paths, never an API client."""
    models = {"dqn": dqn_model, "marl": marl_model}
    for name, path in models.items():
        if path is not None:
            read_model(path, cooperative=name == "marl")
    service = Service(cfg, models)
    app = web.Application(middlewares=[errors], client_max_size=8192)
    base = "/api/v1/sessions"
    app.add_routes([
        web.get("/api/v1/health", service.health),
        web.get(base, service.listing), web.post(base, service.create),
        web.get(base+"/{id}", service.get), web.get(base+"/{id}/network", service.get),
        web.post(base+"/{id}/control", service.control),
        web.get(base+"/{id}/stream", service.stream),
    ])
    install(app, service)
    app.on_shutdown.append(service.shutdown)
    return app
