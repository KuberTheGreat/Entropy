"""Generate a deterministic grid with one protected approach at a time."""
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
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
    # Strip the generated timestamp and local file paths.
    raw = path.read_bytes()
    path.write_bytes(raw[raw.index(b"<net "):])
    net = sumolib.net.readNet(str(path))
    programs = ET.parse(path).findall("tlLogic")
    count = g["columns"] * g["rows"]
    if len(net.getTrafficLights()) != count or len(programs) != count:
        raise ValueError(f"Expected {count} signalized junctions")
    for logic in programs:
        phases = logic.findall("phase")
        if len(phases) != 12:
            raise ValueError("Expected four green/yellow/clearance sequences")
        links = net.getTLS(logic.get("id")).getConnections()
        served = set()
        for i in range(0, 12, 3):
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
        if len(served) != 4:
            raise ValueError("Each incoming road must receive green")
    return net
