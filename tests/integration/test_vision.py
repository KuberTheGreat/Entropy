"""Paired WebSocket contract and resource ownership on a real SUMO grid."""
import asyncio
from pathlib import Path

from aiohttp.test_utils import TestClient, TestServer

from entropy.api import create_app
from entropy.utils.config import load

BASE = "/api/v1"
SPEC = dict(controllers=["fixed_time", "adaptive"], seed=42, scenario="normal")


def server(tmp_path):
    cfg = dict(load(Path("configs/smoke.yaml")), duration_s=5, output_dir=str(tmp_path))
    return TestClient(TestServer(create_app(cfg)))


def test_preview_and_validation(tmp_path):
    async def check():
        async with server(tmp_path) as client:
            assert "ENTROPY Vision" in await (await client.get("/")).text()
            for name in ("app.js", "city.js", "mark.svg", "vision.css"):
                assert (await client.get("/vision/"+name)).status == 200
            assert (await client.get("/vision/.env")).status == 404
            info = await (await client.get(BASE+"/vision")).json()
            assert len(info["geometry"]["junctions"]) == 9
            for bad in [dict(SPEC, controllers=["marl", "adaptive"]), dict(SPEC, seed=True),
                        dict(SPEC, controllers=["adaptive"]*2), dict(SPEC, scenario="other")]:
                async with client.ws_connect(BASE+"/compare") as ws:
                    await ws.send_json(bad)
                    assert "error" in await ws.receive_json(timeout=4)
            assert await (await client.get(BASE+"/sessions")).json() == []
    asyncio.run(check())


def test_lockstep_and_export(tmp_path):
    async def check():
        async with server(tmp_path) as client:
            async with client.ws_connect(BASE+"/compare") as ws:
                await ws.send_json(SPEC)
                ready = await ws.receive_json(timeout=15)
                assert ready["type"] == "ready"
                left, right = ready["states"]
                assert [left["controller"], right["controller"]] == SPEC["controllers"]
                path = BASE+"/sessions/"+left["id"]+"/control"
                assert (await client.post(path, json={"action": "resume"})).status == 409
                for step in range(1, 6):
                    await ws.send_str("step")
                    data = await ws.receive_json(timeout=10)
                    assert data["type"] == "frame"
                    assert [s["time_s"] for s in data["states"]] == [step, step]
                assert all(s["status"] == "completed" for s in data["states"])
                for file in ("grid.net.xml", "demand.rou.xml", "config.yaml"):
                    assert (tmp_path/left["run"]/file).read_bytes() == (tmp_path/right["run"]/file).read_bytes()
                for state in data["states"]:
                    assert (tmp_path/state["run"]/"summary.json").exists()
    asyncio.run(check())


def test_disconnect_releases_both_sessions(tmp_path):
    async def check():
        async with server(tmp_path) as client:
            async with client.ws_connect(BASE+"/compare") as ws:
                await ws.send_json(SPEC)
                assert (await ws.receive_json(timeout=15))["type"] == "ready"
            async with asyncio.timeout(10):
                while True:
                    states = await (await client.get(BASE+"/sessions")).json()
                    if [s["status"] for s in states] == ["stopped", "stopped"]:
                        break
                    await asyncio.sleep(.05)
    asyncio.run(check())


def test_matched_interventions_and_nonfatal_rejection(tmp_path):
    async def check():
        async with server(tmp_path) as client:
            async with client.ws_connect(BASE+"/compare") as ws:
                await ws.send_json(SPEC)
                ready = await ws.receive_json(timeout=15)
                assert len(ready["network"]["roads"]) == 24
                rescue = dict(kind="ambulance", edge="A1B1", priority=True)
                for t, request in enumerate([
                    rescue, dict(kind="incident", edge="B0B1", duration_s=30),
                    dict(kind="surge", edge="A2B2", duration_s=60), dict(kind="clear")
                ]):
                    await ws.send_json({"event": request})
                    msg = await ws.receive_json(timeout=5)
                    assert msg["event"] == dict(request, time_s=t)
                    for state in msg["states"]:
                        assert state["time_s"] == t+1
                        assert state["frame"]["chaos"]["ambulance"]["priority"]
                    await ws.send_json({"event": rescue})
                    assert (await ws.receive_json(timeout=5))["type"] == "rejected"
                await ws.send_str("step")
                left, right = (await ws.receive_json(timeout=10))["states"]
                assert left["planned"] == right["planned"] == 4
                assert not left["frame"]["chaos"]["road"] and not right["frame"]["chaos"]["surge"]
                assert (tmp_path/left["run"]/"events.json").read_bytes() == (
                    tmp_path/right["run"]/"events.json").read_bytes()
    asyncio.run(check())


def test_berkeley_pair(tmp_path):
    async def check():
        async with server(tmp_path) as client:
            assert (await client.get(BASE+"/vision?network=invalid")).status == 400
            info = await (await client.get(BASE+"/vision?network=berkeley")).json()
            assert info["geometry"]["osm"]
            assert len(info["geometry"]["junctions"]) == 8
            async with client.ws_connect(BASE+"/compare") as ws:
                await ws.send_json(dict(SPEC, network="berkeley"))
                ready = await ws.receive_json(timeout=20)
                assert ready["network"]["lanes"] == info["geometry"]["lanes"]
                for _ in range(5):
                    await ws.send_str("step")
                    frame = await ws.receive_json(timeout=10)
                    assert frame["type"] == "frame"
                assert all(s["status"] == "completed" for s in frame["states"])
    asyncio.run(check())
