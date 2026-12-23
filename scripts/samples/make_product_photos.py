"""Draw made-up product photos for the sample candle maker (S46-13), to upload at the checkpoint
of sprint 46 through the Posts page.

Run: ``backend/.venv/Scripts/python scripts/samples/make_product_photos.py OUTDIR``. OUTDIR is a
scratch folder outside the repo; the pictures are never kept in the repo. One picture a product of
the sample's data file (``catalog/scenarios/specs/candle_studio.json``): a plain colour, a simple
container shape and the product's name, 1080 x 1350 (the upright size of a photo post). Nothing is
a real photo: every picture is drawn here with OpenCV.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "backend" / "catalog" / "scenarios" / "specs" / "candle_studio.json"
WIDTH, HEIGHT = 1080, 1350
# Background and shape colours (blue, green, red), one pair a product in turn
COLOURS = (
    ((214, 226, 245), (120, 140, 200)),
    ((205, 228, 214), (90, 140, 110)),
    ((236, 228, 210), (150, 130, 95)),
    ((226, 214, 238), (140, 110, 170)),
)


def products(spec: Path = SPEC) -> list[tuple[str, str]]:
    """The key and name of each product of the sample."""
    data = json.loads(spec.read_text(encoding="utf-8"))
    return [(each["key"], each["name"]) for each in data["products"]]


def _lines(name: str, most: int = 18) -> list[str]:
    """The name in lines of at most ``most`` letters."""
    lines: list[str] = []
    for word in name.split():
        if lines and len(lines[-1]) + 1 + len(word) <= most:
            lines[-1] += f" {word}"
        else:
            lines.append(word)
    return lines


def draw(name: str, number: int) -> np.ndarray:
    """One picture: the background, a rounded container with a lid and a flame, and the name."""
    back, shape = COLOURS[number % len(COLOURS)]
    picture = np.full((HEIGHT, WIDTH, 3), back, dtype=np.uint8)
    left, right, top, bottom = 340, 740, 430, 900
    middle, half = (left + right) // 2, (right - left) // 2
    cv2.rectangle(picture, (left, top), (right, bottom), shape, thickness=-1)
    cv2.ellipse(picture, (middle, bottom), (half, 40), 0, 0, 180, shape, -1)
    cv2.ellipse(picture, (middle, top), (half, 40), 0, 0, 360, (240, 240, 240), -1)
    # A label on the container and a small flame above it
    cv2.rectangle(picture, (left + 60, 600), (right - 60, 740), (250, 250, 250), thickness=-1)
    cv2.ellipse(picture, (middle, top - 70), (22, 50), 0, 0, 360, (60, 170, 250), -1)
    cv2.line(picture, (middle, top - 20), (middle, top), (40, 40, 40), 4)
    y = 1040
    for line in _lines(name):
        size, _ = cv2.getTextSize(line, cv2.FONT_HERSHEY_DUPLEX, 2.0, 3)
        at = ((WIDTH - size[0]) // 2, y)
        font = cv2.FONT_HERSHEY_DUPLEX
        cv2.putText(picture, line, at, font, 2.0, (50, 50, 50), 3, cv2.LINE_AA)
        y += size[1] + 30
    return picture


def file_name(key: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", key.lower()).strip("_") + ".jpg"


def write(outdir: Path, spec: Path = SPEC) -> list[Path]:
    outdir = outdir.resolve()
    if outdir == ROOT or ROOT in outdir.parents:
        raise SystemExit("Give a scratch folder outside the repo: the pictures are not kept in it.")
    outdir.mkdir(parents=True, exist_ok=True)
    made = []
    for number, (key, name) in enumerate(products(spec)):
        path = outdir / file_name(key)
        ok, encoded = cv2.imencode(".jpg", draw(name, number), [cv2.IMWRITE_JPEG_QUALITY, 88])
        if not ok:
            raise SystemExit(f"Could not draw {name}.")
        path.write_bytes(encoded.tobytes())
        made.append(path)
    return made


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Run: make_product_photos.py OUTDIR")
    for path in write(Path(sys.argv[1])):
        print(f"Wrote {path}.")


if __name__ == "__main__":
    main()
