"""Seeded departures over connected boundary-to-boundary shortest paths."""
from pathlib import Path
from random import Random
import xml.etree.ElementTree as ET

from sumolib.net import Net


def generate(net: Net, cfg: dict, scenario: str, path: Path) -> int:
    rng = Random(cfg["seed"])
    edges = sorted(net.getEdges(), key=lambda e: e.getID())
    entries = [e for e in edges if len(e.getFromNode().getIncoming()) == 1]
    exits = [e for e in edges if len(e.getToNode().getOutgoing()) == 1]
    if "osm" in cfg:
        entries = [e for e in edges if e.getFromNode().getType() == "dead_end"]
        exits = [e for e in edges if e.getToNode().getType() == "dead_end"]
    routes = []
    for start in entries:
        for end in exits:
            if start.getFromNode() == end.getToNode():
                continue
            route, _ = net.getShortestPath(start, end, vClass="passenger")
            if "osm" in cfg and (not route or not any(e.getTLS() for e in route[:-1])):
                continue
            if not route:
                raise ValueError(f"No path from {start.getID()} to {end.getID()}")
            routes.append(" ".join(e.getID() for e in route))
    if not routes:
        raise ValueError("No reachable signalized boundary routes")
    steps = round(cfg["duration_s"] / cfg["step_s"])
    count = round(cfg["vehicles_per_hour"][scenario] * cfg["duration_s"] / 3600)
    root = ET.Element("routes")
    for i, t in enumerate(sorted(rng.randrange(steps) for _ in range(count))):
        vehicle = ET.SubElement(root, "vehicle", id=f"v{i}", depart=f"{t*cfg['step_s']:.3f}",
                                departLane="best")
        ET.SubElement(vehicle, "route", edges=rng.choice(routes))
    ET.indent(root)
    ET.ElementTree(root).write(path, encoding="utf-8")
    return count
