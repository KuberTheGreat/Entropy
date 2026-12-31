"""Validate complete experiment specifications before launching SUMO."""
from math import isfinite
from pathlib import Path

import yaml


def load(path: Path, seed: int | None = None) -> dict:
    cfg = yaml.safe_load(path.read_text())
    # Day 1 configurations did not include adaptive timings.
    if isinstance(cfg, dict):
        cfg.setdefault("adaptive", {"min_green_s": 6, "max_green_s": 25})
    schema = {
        "adaptive": {"min_green_s": (1, 600), "max_green_s": (2, 600)},
        "grid": {"rows": (2, 26), "columns": (2, 26), "spacing_m": (80, 5000),
                 "lanes": (1, 4), "speed_mps": (1., 20)},
        "signal": {"green_s": (1, 600), "yellow_s": (3, 60), "all_red_s": (1, 60)},
        "vehicles_per_hour": {s: (1, 100000) for s in ("low", "normal", "rush-hour")},
        "duration_s": (1, 86400), "step_s": (.001, 1), "seed": (0, 2147483647),
        "output_dir": str,
    }
    if seed is not None and isinstance(cfg, dict):
        cfg["seed"] = seed

    def validate(obj, spec, name):
        if isinstance(spec, dict):
            if not isinstance(obj, dict) or obj.keys() != spec.keys():
                raise ValueError(f"{name} requires exactly {', '.join(spec)}")
            for key, rule in spec.items():
                validate(obj[key], rule, f"{name}.{key}")
        elif spec is str:
            if not isinstance(obj, str) or not obj.strip():
                raise ValueError(f"{name} needs a directory path")
        else:
            lo, hi = spec
            types = (int,) if isinstance(lo, int) else (int, float)
            if type(obj) not in types or not lo <= obj <= hi or not isfinite(obj):
                raise ValueError(f"{name} must be {types} in [{lo}, {hi}]")

    if isinstance(cfg, dict) and "osm" in cfg:
        schema["osm"] = {"file": str, "sha256": str}
    validate(cfg, schema, "config")
    if cfg["adaptive"]["min_green_s"] > cfg["adaptive"]["max_green_s"]:
        raise ValueError("min_green_s must not exceed max_green_s")
    ms = cfg["step_s"] * 1000
    if ms != int(ms) or 1000 % int(ms):
        raise ValueError("step_s must divide one second into whole millisecond steps")
    if cfg["signal"]["yellow_s"] * 3.5 < cfg["grid"]["speed_mps"]:
        raise ValueError("increase yellow_s to at least speed_mps / 3.5")
    return cfg
