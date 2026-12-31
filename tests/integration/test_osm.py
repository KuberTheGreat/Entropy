from pathlib import Path
import xml.etree.ElementTree as ET

import pytest
import sumolib

from entropy import replay
from entropy.utils.config import load


def test_osm_inputs(tmp_path):
    cfg = load(Path("configs/berkeley.yaml"))
    source = tmp_path/"source"
    replay.prepare(source, cfg, "normal")
    net = sumolib.net.readNet(str(source/"grid.net.xml"))
    assert len(net.getTrafficLights()) == 8
    assert len(net.getEdges()) == 64
    assert replay.planned(source) == 180
    for route in ET.parse(source/"demand.rou.xml").iter("route"):
        edges = [net.getEdge(key) for key in route.get("edges").split()]
        assert any(e.getTLS() for e in edges[:-1])
        assert edges[0].getFromNode().getType() == edges[-1].getToNode().getType() == "dead_end"
        assert all(b in a.getOutgoing() for a, b in zip(edges, edges[1:]))
    assert replay.restore(source, tmp_path/"copy") == (cfg, "normal")
    cfg["osm"]["sha256"] = "0"*64
    with pytest.raises(ValueError, match="checksum"):
        replay.prepare(tmp_path/"bad", cfg, "normal")
