"""Seal and verify local scenario inputs independently of controller selection."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET

import yaml

from entropy.simulation import demand, network
from entropy.utils.config import load
from entropy.utils.logging import event

FILES = ("grid.net.xml", "demand.rou.xml", "config.yaml")


def version() -> str:
    return subprocess.check_output([network.binary("sumo"), "--version"], text=True).splitlines()[0]


def seal(folder: Path, scenario: str) -> dict:
    manifest = dict(scenario=scenario, sumo=version(),
                    hashes={name: sha256((folder/name).read_bytes()).hexdigest() for name in FILES})
    (folder/"manifest.json").write_text(json.dumps(manifest, indent=2))
    return manifest


def prepare(folder: Path, cfg: dict, scenario: str) -> None:
    """Create once. Never regenerate the inputs in an existing directory."""
    folder.mkdir(parents=True, exist_ok=False)
    (folder/"config.yaml").write_text(yaml.safe_dump(cfg))
    net = network.generate(cfg, folder/"grid.net.xml")
    demand.generate(net, cfg, scenario, folder/"demand.rou.xml")
    seal(folder, scenario)


def describe(source: Path) -> dict:
    """Accept legacy Day 1 folders only when their original metadata is present."""
    if (source/"manifest.json").is_file():
        metadata = json.loads((source/"manifest.json").read_text())
        if not isinstance(metadata, dict) or not isinstance(metadata.get("hashes"), dict):
            raise ValueError("Invalid replay manifest")
    else:
        metadata = yaml.safe_load((source/"run.yaml").read_text())
        raw = yaml.safe_load((source/"config.yaml").read_text())
        if "adaptive" in raw or metadata.get("seed") != raw.get("seed"):
            raise ValueError("Missing replay manifest or inconsistent legacy seed")
        metadata = dict(scenario=metadata.get("scenario"), sumo=metadata.get("sumo"))
    if metadata.get("scenario") not in ("low", "normal", "rush-hour"):
        raise ValueError("Invalid replay scenario")
    return metadata


def restore(source: Path, folder: Path) -> tuple[dict, str]:
    """Verify the exact bytes copied, including the original seed and horizon."""
    manifest = describe(source)
    events = source/"events.json"
    digest = manifest.pop("events_sha256", None)
    if events.exists() or digest is not None:
        if not events.is_file() or sha256(events.read_bytes()).hexdigest() != digest:
            raise ValueError("Replay event checksum mismatch")
    inputs = {name: (source/name).read_bytes() for name in FILES}
    hashes = {k: sha256(v).hexdigest() for k, v in inputs.items()}
    if "hashes" not in manifest:
        event("legacy_replay_no_original_checksums", source=source)
        manifest["hashes"] = hashes
    if manifest["hashes"] != hashes:
        raise ValueError(f"Replay checksum mismatch in {source}")
    if manifest.get("sumo") != version():
        raise ValueError("Replay requires the recorded SUMO version")
    folder.mkdir(parents=True, exist_ok=False)
    for name, data in inputs.items():
        (folder/name).write_bytes(data)
    (folder/"manifest.json").write_text(json.dumps(manifest, indent=2))
    return load(folder/"config.yaml"), manifest["scenario"]


def planned(folder: Path) -> int:
    return len(ET.parse(folder/"demand.rou.xml").findall("vehicle"))
