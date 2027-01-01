"""Produce a compact, display-only replay from four locally verified benchmark cases."""
import argparse
import base64
import gzip
import json
from pathlib import Path

from entropy.api.session import open_episode
from entropy.utils.config import load


def capture(case: Path) -> bytes:
    cfg = load(case/"inputs/config.yaml")
    if cfg["seed"] != 42 or cfg["duration_s"] != 600 or cfg["step_s"] != 1 or "osm" in cfg:
        raise ValueError("Expected the 600 s normal grid benchmark for seed 42")
    tracks = {}
    shared = None
    for name in ("fixed_time", "adaptive", "dqn", "marl"):
        source = case/name
        ep, net, initial = open_episode(cfg, "normal", name, None, source)
        try:
            if shared is not None and net != shared:
                raise ValueError("Unmatched network or demand")
            shared = net
            keys = sorted(net["junctions"])
            frames = [[[], [initial["signals"][k] for k in keys], 0, 0]]
            while not ep.env.done:
                obs = ep.step()
                cars = [[int(key[1:]), *(round(x*10) for x in v["position"]),
                         round(v["angle"]), int(v["speed"] < .1)]
                        for key, v in obs["vehicles"].items()]
                frames.append([cars, [obs["signals"][k] for k in keys],
                               len(ep.metrics.trips), int(ep.metrics.wait)])
            expected = json.loads((source/"summary.json").read_text())
            if ep.metrics.summary() != expected or expected["planned"] != 180:
                raise ValueError(f"Benchmark mismatch for {name}")
            tracks[name] = frames
            print(name, len(frames), frames[-1][2:])
        finally:
            ep.env.close()
    geometry = {key: shared[key] for key in ("lanes", "junctions", "controlled_lanes")}
    data = json.dumps(dict(geometry=geometry, tracks=tracks), separators=(",", ":")).encode()
    return base64.b64encode(gzip.compress(data, mtime=0))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("case", type=Path)
    payload = capture(parser.parse_args().case)
    Path("portfolio/motion.js").write_bytes(b'const entropyMotion = "' + payload + b'";\n')
