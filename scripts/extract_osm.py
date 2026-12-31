"""Retain public road geometry and signal nodes from a small trusted OSM XML extract."""
import argparse
from pathlib import Path
import xml.etree.ElementTree as ET


def extract(source: Path, destination: Path) -> None:
    root = ET.parse(source).getroot()
    out = ET.Element("osm", version="0.6", attribution="https://www.openstreetmap.org/copyright")
    ways, refs = [], set()
    for way in root.findall("way"):
        tags = {t.get("k"): t.get("v") for t in way.findall("tag")}
        if tags.get("highway") not in {"primary", "secondary", "tertiary", "residential", "unclassified"}:
            continue
        if any(tags.get(k) in ("private", "no") for k in ("motor_vehicle", "access", "vehicle")):
            continue
        clean = ET.Element("way", id=way.attrib["id"])
        for nd in way.findall("nd"):
            refs.add(nd.attrib["ref"])
            clean.append(nd)
        for key in ("highway", "name", "oneway", "junction", "maxspeed", "lanes", "lanes:forward", "lanes:backward"):
            if key in tags:
                ET.SubElement(clean, "tag", k=key, v=tags[key])
        ways.append(clean)
    for node in root.findall("node"):
        if node.attrib["id"] in refs:
            clean = ET.SubElement(out, "node", {k: node.attrib[k] for k in ("id", "lat", "lon")})
            if node.find("tag[@k='highway'][@v='traffic_signals']") is not None:
                ET.SubElement(clean, "tag", k="highway", v="traffic_signals")
    if len(out) != len(refs) or not ways:
        raise ValueError("Supply a complete road extract")
    out.extend(ways)
    ET.indent(out)
    ET.ElementTree(out).write(destination, encoding="utf-8", xml_declaration=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    extract(args.source, args.destination)
