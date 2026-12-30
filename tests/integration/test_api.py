"""HTTP and WebSocket integration tests using real loopback SUMO children."""
import asyncio
import json
from pathlib import Path

from aiohttp.test_utils import TestClient, TestServer

from entropy.api import create_app
from entropy.simulation.environment import Environment
from entropy.training import train, train_marl
from entropy.utils.config import load

BASE = "/api/v1/sessions"


def config(tmp_path):
    return dict(load(Path("configs/smoke.yaml")), output_dir=str(tmp_path))


def test_request_validation(tmp_path):
    async def check():
        async with TestClient(TestServer(create_app(config(tmp_path)))) as client:
            health = await (await client.get("/api/v1/health")).json()
            assert health["controllers"] == dict(fixed_time=True, adaptive=True, dqn=False, marl=False)
            for bad in ([], {"seed": True}, {"controller": "other"}, {"scenario": "../"},
                        {"model": "file"}, {"speed": 0}, {"replay": "id", "seed": 3}):
                assert (await client.post(BASE, json=bad)).status == 400
            assert (await client.post(BASE, data="bad")).status == 400
            assert (await client.post(BASE, json={"controller": "marl"})).status == 409
            assert (await client.get(BASE+"/missing")).status == 404
            assert (await client.get(BASE, headers={"Origin": "https://example.org"})).status == 403
            assert await (await client.get(BASE)).json() == []
    asyncio.run(check())


def test_controls_and_disconnect(tmp_path):
    async def check():
        async with TestClient(TestServer(create_app(config(tmp_path)))) as client:
            info = await (await client.post(BASE, json={"speed": .1})).json()
            url = BASE+"/"+info["id"]

            async def control(action, **kwargs):
                return await client.post(url+"/control", json=dict(action=action, **kwargs))

            assert (await control("pause")).status == 409
            assert (await control("speed", speed=101)).status == 400
            assert (await control("speed", speed=1)).status == 200
            async with client.ws_connect(url+"/stream") as a, client.ws_connect(url+"/stream") as b:
                for ws in (a, b):
                    assert (await ws.receive_json(timeout=3))["status"] == "paused"
                state = await (await control("step")).json()
                for ws in (a, b):
                    assert await ws.receive_json(timeout=3) == state
                assert state["time_s"] == 1 and len(state["frame"]["signals"]) == 9
            assert (await control("resume")).status == 200
            assert (await control("step")).status == 409
            paused = await (await control("pause")).json()
            await asyncio.sleep(.05)
            assert await (await client.get(url)).json() == paused
            stopped = await (await control("stop")).json()
            assert stopped["status"] == "stopped"
            assert stopped["summary"]["duration_s"] == paused["time_s"]
            record = json.loads((tmp_path/info["run"]/"session.json").read_text())
            assert [c["action"] for c in record["controls"]] == [
                "create", "speed", "step", "resume", "pause", "stop"]
            assert (await control("resume")).status == 409
            async with client.ws_connect(url+"/stream") as ws:
                assert await ws.receive_json(timeout=3) == stopped
    asyncio.run(check())


def test_concurrent_replay_over_websockets(tmp_path):
    cfg = config(tmp_path)
    central = train(cfg, 2, 31)/"dqn.npz"
    team = train_marl(cfg, 1, 31)/"marl.npz"

    async def check():
        app = create_app(dict(cfg, duration_s=30), central, team)
        async with TestClient(TestServer(app)) as client:
            runs = []
            for policy in ("fixed_time", "adaptive", "dqn", "marl"):
                payload = dict(controller=policy, speed=50)
                if runs:
                    payload["replay"] = runs[0]["id"]
                response = await client.post(BASE, json=payload)
                assert response.status == 201
                runs.append(await response.json())
            assert (await client.post(BASE, json={})).status == 409
            assert len(await (await client.get(BASE)).json()) == 4

            async def watch(run):
                url = BASE+"/"+run["id"]
                net = await (await client.get(url+"/network")).json()
                assert len(net["junctions"]) == 9 and len(net["lanes"]) == 48
                async with client.ws_connect(url+"/stream") as ws:
                    state = await ws.receive_json(timeout=5)
                    assert state["sequence"] == 0
                    await (await client.post(url+"/control", json={"action": "resume"})).read()
                    while state["status"] != "completed":
                        nxt = await ws.receive_json(timeout=10)
                        assert nxt["sequence"] > state["sequence"]
                        state = nxt
                    assert state["time_s"] == state["frame"]["metrics"]["time_s"] == 30
                    folder = tmp_path/run["run"]
                    assert json.loads((folder/"summary.json").read_text()) == state["summary"]
                    decision = state["frame"]["decision"]
                    if run["controller"] == "marl":
                        assert len(decision["rules"]) == 9
                    elif run["controller"] == "dqn":
                        assert decision["rules"] in (0, 1, 2)
                    else:
                        assert decision is None
                return net
            networks = await asyncio.gather(*(watch(run) for run in runs))
            assert all(n == networks[0] for n in networks)
            replay = await (await client.post(BASE, json={"replay": runs[-1]["id"]})).json()
            assert replay["controller"] == "marl"
            assert (tmp_path/replay["run"]/"marl.npz").read_bytes() == team.read_bytes()
    asyncio.run(check())


def test_server_shutdown_stops_paused_child(tmp_path, monkeypatch):
    children = []
    original = Environment.__enter__

    def track(env):
        result = original(env)
        children.append(env.process)
        return result

    monkeypatch.setattr(Environment, "__enter__", track)

    async def check():
        async with TestClient(TestServer(create_app(config(tmp_path)))) as client:
            response = await client.post(BASE, json={})
            assert response.status == 201 and children[0].poll() is None
    asyncio.run(check())
    assert children[0].poll() == 0


def test_failed_step_is_terminal(tmp_path, monkeypatch):
    children = []

    def fail(env):
        children.append(env.process)
        raise RuntimeError("injected step failure")

    monkeypatch.setattr(Environment, "step", fail)

    async def check():
        async with TestClient(TestServer(create_app(config(tmp_path)))) as client:
            session = await (await client.post(BASE, json={})).json()
            url = BASE+"/"+session["id"]+"/control"
            state = await (await client.post(url, json={"action": "step"})).json()
            assert state["status"] == "failed" and state["error"]
            assert children[0].poll() == 0
            assert (await client.post(url, json={"action": "resume"})).status == 409
    asyncio.run(check())
