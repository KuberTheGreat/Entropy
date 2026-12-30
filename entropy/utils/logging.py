import json
import logging


def event(name: str, **fields: object) -> None:
    """Emit a machine-readable event on stderr."""
    logging.info(json.dumps({"event": name, **fields}, default=str))
