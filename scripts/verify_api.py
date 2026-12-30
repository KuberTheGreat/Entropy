"""Exercise a running ENTROPY server with four concurrent matched sessions."""
import argparse
import asyncio
from pathlib import Path

from aiohttp import ClientSession, ClientTimeout


async def verify(port: int, reference: Path | None, output: Path) -> None:
    base = f"http://127.0.0.1:{port}/api/v1"
    async with ClientSession(raise_for_status=True, timeout=ClientTimeout(total=60)) as client:
        health = await (await client.get(base+"/health")).json()
        if not all(health["controllers"].values()):
            raise RuntimeError("Supply both checkpoints to entropy serve")
        sessions = []
        hashes = None
        try:
            for policy in ("fixed_time", "adaptive", "dqn", "marl"):
                payload = {"controller": policy, "speed": 50}
                if sessions:
                    payload["replay"] = sessions[0]["id"]
                else:
                    payload.update(scenario="normal", seed=42)
                created = await (await client.post(base+"/sessions", json=payload)).json()
                sessions.append(created)
                url = base+"/sessions/"+created["id"]
                network = await (await client.get(url+"/network")).json()
                if hashes is not None and hashes != network["hashes"]:
                    raise RuntimeError("Input mismatch")
                hashes = network["hashes"]

            async def watch(session: dict) -> None:
                url = base+"/sessions/"+session["id"]
                policy = session["controller"]
                async with client.ws_connect(url+"/stream") as ws:
                    state = await ws.receive_json(timeout=15)
                    if state["status"] != "paused":
                        raise RuntimeError("Expected a paused session")
                    await (await client.post(url+"/control", json={"action": "resume"})).read()
                    frames = 0
                    while state["status"] != "completed":
                        nxt = await ws.receive_json(timeout=30)
                        if nxt["sequence"] <= state["sequence"] or nxt["status"] in ("stopped", "failed"):
                            raise RuntimeError(f"Invalid state in {policy}")
                        frames += nxt["time_s"] > state["time_s"]
                        state = nxt
                    print(policy, session["run"], frames, "advancing frames", state["summary"], flush=True)
                if reference:
                    files = ["timeseries.csv", "summary.json", "completed_trips_s.json",
                             "grid.net.xml", "demand.rou.xml", "config.yaml"]
                    if policy in ("dqn", "marl"):
                        files.append("actions.json")
                    for name in files:
                        if (output/session["run"]/name).read_bytes() != (reference/policy/name).read_bytes():
                            raise RuntimeError(f"{policy} diverged on {name}")

            await asyncio.gather(*(watch(s) for s in sessions))
        finally:
            for s in sessions:
                url = base+"/sessions/"+s["id"]
                if (await (await client.get(url)).json())["status"] in ("paused", "running"):
                    await (await client.post(url+"/control", json={"action": "stop"})).read()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--reference", type=Path, help="Local benchmark normal/42 folder")
    parser.add_argument("--output", type=Path, default=Path("outputs"))
    args = parser.parse_args()
    asyncio.run(verify(args.port, args.reference, args.output))
