"""Detect setup drift between CLI, native development and container builds."""
from pathlib import Path
import tomllib

from entropy import __version__


def test_pinned_runtime():
    project = tomllib.loads(Path("pyproject.toml").read_text())["project"]
    assert project["version"] == __version__
    runtime = Path("requirements-runtime.txt").read_text().splitlines()
    assert set(project["dependencies"]) == set(runtime)
    for name in ("requirements-linux.txt", "requirements.txt"):
        assert "-r requirements-runtime.txt" in Path(name).read_text().splitlines()
    assert "eclipse-sumo==1.29.0" in Path("requirements-linux.txt").read_text()
