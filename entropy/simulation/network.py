"""Generate a deterministic grid with one protected approach at a time."""
from hashlib import sha256
import os
from pathlib import Path
from shutil import which
import subprocess
import xml.etree.ElementTree as ET

import sumolib


def binary(name: str) -> str:
    framework = Path("/Library/Frameworks/EclipseSUMO.framework/EclipseSUMO")
    home = Path(os.getenv("SUMO_HOME", framework / "share/sumo"))
    if (home / "data/xsd").exists():
        os.environ.setdefault("SUMO_HOME", str(home))
    for folder in (home / "bin", home.parent.parent / "bin", framework / "bin"):
        if path := which(name) or which(str(folder / name)):
            return path
    raise FileNotFoundError(f"Install Eclipse SUMO and add {name} to PATH")


def generate(cfg: dict, path: Path) -> sumolib.net.Net:
    g, s = cfg["grid"], cfg["signal"]
    path.parent.mkdir(parents=True, exist_ok=True)
    options = {
        "grid.x-number": g["columns"], "grid.y-number": g["rows"],
        "grid.length": g["spacing_m"], "grid.attach-length": g["spacing_m"],
        "default.lanenumber": g["lanes"], "default.speed": g["speed_mps"],
        "tls.guess.threshold": 1, "tls.layout": "incoming",
        "tls.green.time": s["green_s"], "tls.yellow.time": s["yellow_s"],
        "tls.allred.time": s["all_red_s"], "output-file": path,
    }
    cmd = [binary("netgenerate"), "--grid", "--tls.guess", "--no-turnarounds"]
    for key, value in options.items():
        cmd.extend(["--" + key, str(value)])
    osm = cfg.get("osm")
    if osm:
        source = Path(osm["file"])
        if sha256(source.read_bytes()).hexdigest() != osm["sha256"]:
            raise ValueError("OSM source checksum mismatch")
        cmd = [binary("netconvert"), "--osm-files", str(source),
               "--keep-edges.by-vclass", "passenger", "--geometry.remove",
               "--junctions.join", "--junctions.join-dist", "18", "--no-turnarounds",
               "--tls.layout", "incoming", "--tls.yellow.time", str(s["yellow_s"]),
               "--tls.allred.time", str(s["all_red_s"]), "--tls.green.time", str(s["green_s"]),
               "--output-file", str(path)]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
    # Strip the generated timestamp and local file paths.
    raw = path.read_bytes()
    path.write_bytes(raw[raw.index(b"<net "):])
    net = sumolib.net.readNet(str(path))
    programs = ET.parse(path).findall("tlLogic")
    count = len(net.getTrafficLights()) if osm else g["columns"] * g["rows"]
    if not count or (osm and any(e.getSpeed() > 3.5*s["yellow_s"] for e in net.getEdges())):
        raise ValueError("Expected signalized roads with adequate yellow time")
    if len(net.getTrafficLights()) != count or len(programs) != count:
        raise ValueError(f"Expected {count} signalized junctions")
    for logic in programs:
        phases = logic.findall("phase")
        if not phases or len(phases) % 3 or (not osm and len(phases) != 12):
            raise ValueError("Expected complete green/yellow/clearance sequences")
        links = net.getTLS(logic.get("id")).getConnections()
        served = set()
        for i in range(0, len(phases), 3):
            green, yellow, red = phases[i:i+3]
            state = green.get("state")
            approaches = {lane.getEdge().getID() for lane, _, idx in links if state[idx] == "G"}
            if (len(approaches) != 1 or set(state) != {"r", "G"}
                    or yellow.get("state") != state.replace("G", "y")
                    or red.get("state") != "r" * len(state)
                    or [float(p.get("duration")) for p in (green, yellow, red)]
                    != [s["green_s"], s["yellow_s"], s["all_red_s"]]):
                raise ValueError(f"Invalid phases at {logic.get('id')}")
            served.update(approaches)
        if served != {lane.getEdge().getID() for lane, _, _ in links} or (not osm and len(served) != 4):
            raise ValueError("Each incoming road must receive green")
    return net
