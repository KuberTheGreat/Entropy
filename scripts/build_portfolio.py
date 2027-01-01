"""Bundle the public case study into a single offline file without run directories."""
from base64 import b64encode
from pathlib import Path


def build(destination: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    html = (root/"portfolio/index.html").read_text()
    for path in ("../entropy/vision/city.js", "motion.js", "replay.js"):
        script = (root/"portfolio"/path).read_text()
        if "</script" in script.lower():
            raise ValueError("Unexpected closing tag in replay script")
        html = html.replace(f'<script src="{path}"></script>', f"<script>{script}</script>")
    for name in ("chaos", "outage", "berkeley"):
        path = f"docs/{name}.png"
        image = b64encode((root/path).read_bytes()).decode("ascii")
        html = html.replace("../"+path, "data:image/png;base64,"+image)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(html)


if __name__ == "__main__":
    build(Path("dist/entropy.html"))
