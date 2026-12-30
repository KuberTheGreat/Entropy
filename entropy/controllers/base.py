from typing import Protocol
from traci.connection import Connection


class Controller(Protocol):
    """Controller lifecycle hooks for a single SUMO connection."""
    name: str

    def reset(self, connection: Connection) -> None: ...
    def step(self, connection: Connection) -> None: ...
