"""Local vehicle-actuated control with bounded green and native clearance."""
from traci import constants as tc
from traci.connection import Connection

from .fixed_time import FixedTime


class Adaptive(FixedTime):
    name = "adaptive"

    def __init__(self, min_green_s: int, max_green_s: int, step_s: float):
        self.minimum, self.maximum, self.dt = min_green_s, max_green_s, step_s

    def reset(self, connection: Connection) -> None:
        super().reset(connection)
        tls = connection.trafficlight
        self.lanes = {key: tls.getControlledLanes(key) for key in tls.getIDList()}
        self.incoming = {key: sorted(set(lanes)) for key, lanes in self.lanes.items()}
        self.elapsed = dict.fromkeys(self.lanes, 0.)

    def step(self, connection: Connection) -> None:
        # Subscriptions describe the last completed interval. A green observed
        # for the first time has already consumed one simulation step.
        if connection.simulation.getTime() == 0:
            return
        tls = connection.trafficlight
        counts = connection.lane.getAllSubscriptionResults()
        for key, values in tls.getAllSubscriptionResults().items():
            state = values[tc.TL_RED_YELLOW_GREEN_STATE]
            if "G" not in state:
                self.elapsed[key] = 0.
                continue
            elapsed = self.elapsed[key] = round(self.elapsed[key] + self.dt, 3)
            if elapsed == self.dt:
                tls.setPhaseDuration(key, self.maximum - elapsed)
            if elapsed < self.minimum:
                continue
            served = {lane for lane, light in zip(self.lanes[key], state) if light == "G"}
            if self.should_release(key, served, counts):
                # Expire only this green. SUMO executes yellow and all-red.
                tls.setPhaseDuration(key, 0)

    def should_release(self, key: str, served: set[str], counts: dict) -> bool:
        return self.release(served, self.incoming[key], counts)

    def release(self, served: set[str], incoming: list[str], counts: dict) -> bool:
        return not any(counts[lane][tc.LAST_STEP_VEHICLE_NUMBER] for lane in served)
