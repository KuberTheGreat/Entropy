"""Timed TraCI interventions. No wall clock or controller-specific inputs."""
import json
from hashlib import sha256
from pathlib import Path

import sumolib


def routes(net: sumolib.net.Net) -> dict:
    """Index each directed internal grid segment and its straight boundary route."""
    signals = {s.getID() for s in net.getTrafficLights()}
    edges = {(e.getFromNode().getID(), e.getToNode().getID()): e for e in net.getEdges()}
    result = {}
    for (a, b), edge in edges.items():
        if a not in signals or b not in signals:
            continue
        x, y = net.getNode(a).getCoord()
        u, v = net.getNode(b).getCoord()
        horizontal = abs(x-u) > abs(y-v)
        axis = 0 if horizontal else 1
        line = [node for node in net.getNodes()
                if abs(node.getCoord()[1-axis] - (y if horizontal else x)) < .1]
        line.sort(key=lambda n: n.getCoord()[axis], reverse=x > u if horizontal else y > v)
        ids = [n.getID() for n in line]
        path = [edges[src, dst] for src, dst in zip(ids, ids[1:])]
        result[edge.getID()] = dict(start=a, end=b, path=[e.getID() for e in path],
                                    lanes=[l.getID() for l in edge.getLanes()],
                                    points=[node.getCoord() for node in line])
    return result


class Chaos:
    """Apply matched requests at step boundaries, then observe independent outcomes."""

    def __init__(self, catalog: dict, cfg: dict):
        self.catalog = catalog
        self.cfg = cfg
        self.events = []
        self.fault = None
        self.road = self.surge = self.mission = None
        self.saved = {}
        self.pending = []
        self.rerouted = 0
        self.requested = []
        self.injected = 0

    def validate(self, request: dict) -> None:
        if not isinstance(request, dict):
            raise ValueError("Expected an event object")
        kind = request.get("kind")
        if len(self.events) >= 64 and kind != "clear":
            raise ValueError("Event limit reached")
        if kind == "clear" and set(request) == {"kind"}:
            return
        if kind == "loss":
            if (set(request) != {"kind", "percent", "duration_s"}
                    or type(request["percent"]) is not int or request["percent"] not in (50, 100)
                    or type(request["duration_s"]) is not int or request["duration_s"] not in (30, 60, 120)):
                raise ValueError("Choose 50 or 100 percent loss and a supported duration")
            if self.fault:
                raise ValueError("Clear the active outage first")
            return
        if kind not in ("incident", "closure", "surge", "ambulance"):
            raise ValueError("Unknown intervention")
        edge = request.get("edge")
        if not isinstance(edge, str) or edge not in self.catalog:
            raise ValueError("Select an internal directed road")
        if kind == "ambulance":
            if set(request) != {"kind", "edge", "priority"} or type(request["priority"]) is not bool:
                raise ValueError("Choose whether to enable priority")
            if self.mission:
                raise ValueError("Only one ambulance dispatch per run")
        else:
            if (set(request) != {"kind", "edge", "duration_s"}
                    or type(request["duration_s"]) is not int or request["duration_s"] not in (30, 60, 120)):
                raise ValueError("Duration must be 30, 60 or 120 seconds")
        if kind in ("incident", "closure") and self.road:
            raise ValueError("Clear the current road event first")
        if kind == "surge" and self.surge:
            raise ValueError("A surge is already active")
        if kind == "closure":
            for other in (self.surge, self.mission):
                if other and edge in self.catalog[other["edge"]]["path"]:
                    raise ValueError("Choose a road outside the reserved route")
        if kind in ("surge", "ambulance") and self.road and self.road["kind"] == "closure":
            if self.road["edge"] in self.catalog[edge]["path"]:
                raise ValueError("Route crosses the closure")

    def _restore(self, c) -> None:
        for lane, (speed, permissions) in self.saved.items():
            if self.road["kind"] == "incident":
                c.lane.setMaxSpeed(lane, speed)
            else:
                c.lane.setDisallowed(lane, permissions)
        self.saved.clear()
        self.road = None

    def _reroute(self, c, ids) -> None:
        edge = self.road["edge"]
        for key in ids:
            vehicle = c.vehicle
            if edge in vehicle.getRoute(key)[vehicle.getRouteIndex(key)+1:]:
                vehicle.rerouteTraveltime(key, currentTravelTimes=False)
                self.rerouted += 1

    def apply(self, c, request: dict, now: float) -> None:
        self.validate(request)
        self.events.append(dict(time_s=now, **request))
        kind = request["kind"]
        if kind == "loss":
            self.fault = dict(**request, until_s=now+request["duration_s"])
            return
        if kind == "clear":
            self.fault = None
            self._restore(c)
            self.surge = None
            return
        edge = request["edge"]
        route = self.catalog[edge]
        if kind in ("incident", "closure"):
            self.road = dict(**request, until_s=now+request["duration_s"])
            for lane in route["lanes"]:
                speed = c.lane.getMaxSpeed(lane)
                permissions = c.lane.getDisallowed(lane)
                self.saved[lane] = (speed, permissions)
                if kind == "incident":
                    c.lane.setMaxSpeed(lane, min(2., speed))
                else:
                    c.lane.setDisallowed(lane, [*permissions, "passenger"])
            if kind == "closure":
                self._reroute(c, c.vehicle.getIDList())
            return
        rid = f"chaos-{len(self.events)}"
        c.route.add(rid, route["path"])
        if kind == "surge":
            self.surge = dict(**request, route=rid, next_s=now, until_s=now+request["duration_s"], count=0)
        else:
            c.vehicletype.copy("DEFAULT_VEHTYPE", "rescue")
            c.vehicletype.setVehicleClass("rescue", "emergency")
            c.vehicletype.setShapeClass("rescue", "emergency")
            c.vehicle.add("ambulance", rid, typeID="rescue", departLane="best")
            self.injected += 1
            self.mission = dict(**request, status="queued", dispatch_s=now, departure_s=None,
                                arrival_s=None, travel_s=None, waiting_s=0.)

    def before(self, c, now: float) -> None:
        """Run after ordinary policy decisions. Only adjust remaining green time."""
        for request in self.pending:
            self.apply(c, request, now)
        self.pending.clear()
        if self.surge and now >= self.surge["next_s"]:
            s = self.surge
            c.vehicle.add(f"{s['route']}-{s['count']}", s["route"], departLane="best")
            s["count"] += 1
            s["next_s"] += 3
            self.injected += 1
        self.requested = []
        if not self.mission or not self.mission["priority"] or self.mission["status"] != "moving":
            return
        timing = self.cfg["adaptive"]
        tls = c.trafficlight
        for key, link, distance, _ in c.vehicle.getNextTLS("ambulance")[:2]:
            if distance > 1.6*self.cfg["grid"]["spacing_m"] or link < 0:
                continue
            self.requested.append(key)
            state = tls.getRedYellowGreenState(key)
            if "G" not in state:
                continue
            spent = tls.getSpentDuration(key)
            if state[link] == "G":
                # Renew only for the next step and only within the configured bound.
                if spent < timing["max_green_s"] and tls.getNextSwitch(key) <= now:
                    tls.setPhaseDuration(key, self.cfg["step_s"])
            elif spent >= timing["min_green_s"]:
                tls.setPhaseDuration(key, 0)

    def after(self, c, obs: dict) -> dict:
        now = obs["time"]
        if self.fault and now >= self.fault["until_s"]:
            self.fault = None
        if self.road and now >= self.road["until_s"]:
            self._restore(c)
        if self.surge and now >= self.surge["until_s"]:
            self.surge = None
        if self.road and self.road["kind"] == "closure":
            self._reroute(c, obs["departed"])
        m = self.mission
        if m:
            timestamp = round(now-self.cfg["step_s"], 3)
            if "ambulance" in obs["departed"]:
                m.update(status="moving", departure_s=timestamp)
            if "ambulance" in obs["arrived"]:
                m.update(status="arrived", arrival_s=timestamp,
                         travel_s=round(timestamp-m["departure_s"], 3))
                self.requested = []
            if "ambulance" in obs["teleports"]:
                m["teleported"] = True
            if obs["vehicles"].get("ambulance", {}).get("speed", 1) < .1:
                m["waiting_s"] = round(m["waiting_s"]+self.cfg["step_s"], 3)
        return self.snapshot()

    def snapshot(self) -> dict:
        return dict(fault=self.fault, road=self.road, surge=dict(self.surge) if self.surge else None,
                    ambulance=dict(self.mission) if self.mission else None,
                    requested=self.requested, rerouted=self.rerouted, injected=self.injected)

    def export(self, folder: Path) -> None:
        (folder/"events.json").write_text(json.dumps(self.events, indent=2))
        manifest = json.loads((folder/"manifest.json").read_text())
        manifest["events_sha256"] = sha256((folder/"events.json").read_bytes()).hexdigest()
        (folder/"manifest.json").write_text(json.dumps(manifest, indent=2))
        (folder/"chaos.json").write_text(json.dumps(self.snapshot(), indent=2))
