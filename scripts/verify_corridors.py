"""Run matched priority-on/off comparisons via the Vision WebSocket."""
import argparse
import asyncio
import csv
from pathlib import Path

from aiohttp import ClientSession

EVENTS = {
    15: dict(kind="surge", edge="A2B2", duration_s=30),
    22: dict(kind="closure", edge="B0B1", duration_s=60),
    95: dict(kind="incident", edge="B2C2", duration_s=60),
}


async def verify(port: int, output: Path) -> None:
    hashes = None
    results = []
    async with ClientSession() as client:
        for controllers in (["fixed_time", "adaptive"], ["dqn", "marl"]):
            for priority in (False, True):
                async with client.ws_connect(f"http://127.0.0.1:{port}/api/v1/compare") as ws:
                    await ws.send_json(dict(controllers=controllers, scenario="normal", seed=42))
                    msg = await ws.receive_json(timeout=30)
                    if msg.get("type") != "ready":
                        raise RuntimeError(msg)
                    if hashes is None:
                        hashes = msg["network"]["hashes"]
                    assert hashes == msg["network"]["hashes"]
                    events = dict(EVENTS)
                    events[3] = dict(kind="ambulance", edge="A1B1", priority=priority)
                    for t in range(600):
                        if t in events:
                            await ws.send_json({"event": events[t]})
                        else:
                            await ws.send_str("step")
                        msg = await ws.receive_json(timeout=30)
                        if msg.get("type") != "frame":
                            raise RuntimeError(msg)
                        if t in events:
                            assert msg["event"] == dict(time_s=t, **events[t])
                        assert all(s["time_s"] == t+1 for s in msg["states"])
                    for state in msg["states"]:
                        summary = state["summary"]
                        assert summary["planned"] == 191
                        chaos = state["frame"]["chaos"]
                        mission = chaos["ambulance"]
                        row = dict(controller=state["controller"], priority=priority,
                                   arrival_s=mission["arrival_s"], travel_s=mission["travel_s"],
                                   waiting_s=mission["waiting_s"], rerouted=chaos["rerouted"],
                                   arrived=summary["arrived"], waiting_vehicle_s=summary["waiting_vehicle_s"],
                                   teleports=summary["teleported_vehicles"], run=state["run"])
                        print(row, flush=True)
                        results.append(row)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=results[0])
        writer.writeheader()
        writer.writerows(results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--output", type=Path, default=Path("outputs/corridors.csv"))
    args = parser.parse_args()
    asyncio.run(verify(args.port, args.output))
