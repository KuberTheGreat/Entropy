from traci.connection import Connection


class FixedTime:
    """Use the validated native static program without overriding its transitions."""
    name = "fixed_time"

    def reset(self, connection: Connection) -> None:
        for signal in connection.trafficlight.getIDList():
            connection.trafficlight.setProgram(signal, "0")

    def step(self, connection: Connection) -> None:
        """SUMO advances the clock and honors clearance phases."""
