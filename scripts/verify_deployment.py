"""Probe a private live deployment with two short SUMO comparisons."""
import argparse
import asyncio

from aiohttp import ClientSession, ClientTimeout


async def verify(port: int) -> None:
    base = f"http://127.0.0.1:{port}"
    api = base + "/api/v1"
    async with ClientSession(timeout=ClientTimeout(total=60), raise_for_status=True) as client:
        health = await (await client.get(api+"/health")).json()
        print("Controllers", health["controllers"], flush=True)
        if health["status"] != "ok" or not all(health["controllers"][p] for p in ("adaptive", "fixed_time")):
            raise RuntimeError("Baseline policies unavailable")
        for path in ("/", "/vision/app.js", "/vision/city.js", "/vision/vision.css"):
            if not await (await client.get(base+path)).read():
                raise RuntimeError(f"Empty asset {path}")
        for network, count in (("default", 9), ("berkeley", 8)):
            url = api+"/vision?network="+network
            preview = await (await client.get(url)).json()
            if len(preview["geometry"]["junctions"]) != count:
                raise RuntimeError(f"Unexpected signal count for {network}")
            async with client.ws_connect(api+"/compare", origin=base) as ws:
                await ws.send_json(dict(controllers=["fixed_time", "adaptive"], seed=42,
                                        scenario="normal", network=network))
                ready = await ws.receive_json(timeout=30)
                if ready["type"] != "ready" or ready["network"]["lanes"] != preview["geometry"]["lanes"]:
                    raise RuntimeError(f"Network mismatch for {network}")
                ids = [s["id"] for s in ready["states"]]
                for tick in range(1, 21):
                    await ws.send_str("step")
                    frame = await ws.receive_json(timeout=10)
                    if [s["time_s"] for s in frame["states"]] != [tick, tick]:
                        raise RuntimeError("Comparison clocks diverged")
                if not all(s["frame"]["vehicles"] for s in frame["states"]):
                    raise RuntimeError("No traffic at 20 seconds")
                await ws.send_str("stop")
            async with asyncio.timeout(30):
                for key in ids:
                    while True:
                        state = await (await client.get(api+"/sessions/"+key)).json()
                        if state["status"] == "stopped" and state["summary"]:
                            break
                        if state["status"] == "failed":
                            raise RuntimeError("Session export failed")
                        await asyncio.sleep(.15)
            print(network, count, "signals, 20 matched steps and two finalized runs", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    asyncio.run(verify(parser.parse_args().port))
