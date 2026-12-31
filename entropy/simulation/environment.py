"""One independent SUMO child and TraCI connection per episode."""
from pathlib import Path
import subprocess
import os
import select
import sys
import time
from contextlib import suppress
from typing import Self

import sumolib
import traci
from traci import constants as tc

from entropy.controllers.base import Controller
from .network import binary
from .chaos import Chaos


class Environment:
    def __init__(self, cfg: dict, folder: Path, controller: Controller, gui: bool = False, delay: int = 200):
        self.cfg, self.folder, self.controller, self.gui = cfg, folder, controller, gui
        self.conn = self.process = None
        self.delay = delay
        self.chaos: Chaos | None = None

    def __enter__(self) -> Self:
        port = sumolib.miscutils.getFreeSocketPort()
        if port is None:
            raise OSError("TraCI requires permission to bind a local TCP port")
        cmd = [binary("sumo-gui" if self.gui else "sumo"), "-n", "grid.net.xml",
               "-r", "demand.rou.xml", "--step-length", str(self.cfg["step_s"]),
               "--seed", str(self.cfg["seed"]), "--remote-port", str(port),
               "--no-step-log", "--tripinfo-output", "trips.xml", "--error-log", "sumo.log"]
        if self.gui:
            (self.folder / "view.xml").write_text(GUI_SETTINGS)
            cmd.extend(["--start", "--quit-on-end", "--window-size", "1100,740",
                        "--window-pos", "40,35", "--gui-settings-file", "view.xml",
                        "--delay", str(self.delay)])
        env = os.environ.copy()
        if self.gui and Path("/tmp/.X11-unix/X0").is_socket():
            env.setdefault("DISPLAY", ":0")
        self.process = subprocess.Popen(cmd, cwd=self.folder, env=env)
        try:
            self.conn = traci.connect(port, proc=self.process, numRetries=100, waitBetweenRetries=.1)
            if self.gui:
                self.conn.gui.setZoom("View #0", 125)
            self.controller.reset(self.conn)
            for lane in self.conn.lane.getIDList():
                if not lane.startswith(":"):
                    self.conn.lane.subscribe(lane, [tc.LAST_STEP_VEHICLE_NUMBER,
                                                    tc.LAST_STEP_VEHICLE_HALTING_NUMBER])
            for signal in self.conn.trafficlight.getIDList():
                self.conn.trafficlight.subscribe(signal, [tc.TL_RED_YELLOW_GREEN_STATE])
            return self
        except BaseException:
            self.close()
            raise

    @property
    def time(self) -> float:
        return self.conn.simulation.getTime()

    @property
    def done(self) -> bool:
        """Fixed horizon keeps runs comparable even if demand finishes early."""
        return self.time >= self.cfg["duration_s"]

    def step(self) -> dict:
        if self.done:
            raise StopIteration
        c = self.conn
        self.controller.step(c)
        if self.chaos:
            self.chaos.before(c, self.time)
        c.simulationStep()
        sim = c.simulation
        departed, arrived = sim.getDepartedIDList(), sim.getArrivedIDList()
        for vehicle in sorted(set(departed).difference(arrived)):
            c.vehicle.subscribe(vehicle, [tc.VAR_POSITION, tc.VAR_ANGLE, tc.VAR_SPEED, tc.VAR_WAITING_TIME,
                                          tc.VAR_CO2EMISSION])
        vehicles = {key: dict(position=v[tc.VAR_POSITION], angle=v[tc.VAR_ANGLE], speed=v[tc.VAR_SPEED],
                              waiting=v[tc.VAR_WAITING_TIME], co2=v[tc.VAR_CO2EMISSION])
                    for key, v in c.vehicle.getAllSubscriptionResults().items()}
        lanes = {key: dict(count=v[tc.LAST_STEP_VEHICLE_NUMBER],
                           queue=v[tc.LAST_STEP_VEHICLE_HALTING_NUMBER])
                 for key, v in c.lane.getAllSubscriptionResults().items()}
        signals = {key: v[tc.TL_RED_YELLOW_GREEN_STATE]
                   for key, v in c.trafficlight.getAllSubscriptionResults().items()}
        obs = dict(time=self.time, vehicles=vehicles, lanes=lanes, signals=signals,
                    departed=departed, arrived=arrived, teleports=sim.getStartingTeleportIDList())
        if self.chaos:
            obs["chaos"] = self.chaos.after(c, obs)
        return obs

    def hold(self) -> None:
        """Leave the final frame interactive until the window or terminal releases it."""
        print("Results saved. Close SUMO or press Enter in this terminal to finish.", flush=True)
        while self.process.poll() is None:
            if sys.stdin.isatty():
                if select.select([sys.stdin], [], [], .25)[0]:
                    sys.stdin.readline()
                    return
            else:
                time.sleep(.25)
        with suppress(traci.FatalTraCIError, OSError):
            self.conn.close(wait=False)
        self.conn = None

    def close(self) -> None:
        try:
            if self.conn is not None:
                self.conn.close(wait=False)
        finally:
            self.conn = None
            if self.process is not None:
                try:
                    self.process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait()
                    raise RuntimeError("SUMO failed to exit cleanly")
                if self.process.returncode:
                    raise RuntimeError(f"SUMO exited with {self.process.returncode}, see {self.folder}/sumo.log")

    def __exit__(self, *exc: object) -> None:
        self.close()


GUI_SETTINGS = """<viewsettings>
  <scheme name="ENTROPY">
    <background backgroundColor="23,33,48" showGrid="0"/>
    <edges laneEdgeMode="0" widthExaggeration="4.8" laneShowBorders="1">
      <colorScheme name="uniform"><entry color="110,135,160" name="road"/></colorScheme>
    </edges>
    <vehicles vehicleMode="1" vehicleQuality="1" vehicle_exaggeration="3.0"
              vehicle_minSize="4" showBlinker="1">
      <colorScheme name="uniform"><entry color="255,133,60"/></colorScheme>
    </vehicles>
  </scheme>
</viewsettings>
"""
