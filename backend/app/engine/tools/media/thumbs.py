"""Thumbnails from real frames (S41-09). Code only, no AI.

1. **Candidates:** a look every ``look_every`` seconds inside the given spans (at least
   ``edge_seconds`` from an edge, so never a frame at a cut). Each look is measured: sharpness
   (the variance of the Laplacian of the grey frame, ``look_width`` wide), light (the mean grey,
   0 to 1) and a face (with the face finder, when the machine has one). The looks are split into
   ``parts`` equal parts, in their order; the sharpest good look of each part is a candidate. A
   good look has good light, a face when any look has one, and is in the top half of all looks
   by sharpness. The candidates are written small (480x270) for a model to look at.
2. **The picture:** ffmpeg takes the frame at full size, scales and crops it to the size (centred
   on the face when one is known), draws a band in the brand colour along the bottom third and
   the words on it, with the bold font that was found first. At most ``most_words`` words.
3. **The checks:** the size (ffprobe), the words, and the frame's sharpness in the top half.

The face finder and the frame readers are given in, so the rules are tested without a model.
Pillow is not used (its licence is not on the list of D193): OpenCV measures, ffmpeg draws.
"""

from __future__ import annotations

import json
import math
import re
import statistics
from collections.abc import Callable
from dataclasses import asdict, dataclass
from functools import cache
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.core.words import one_spelling
from app.engine.catalog.paths import catalog_file
from app.engine.tools.jobs import JobFailed
from app.engine.tools.media import ffmpeg

# x, y, w, h, score, in the pixels of the picture that was looked at
Face = tuple[float, float, float, float, float]
FaceFinder = Callable[[Any], list[Face]]
# (start, end, every) -> [(t, picture)], pictures as BGR arrays (``reframe.frame_reader``)
FrameReader = Callable[[float, float, float], list[tuple[float, Any]]]
# Frames are read in pieces of at most this many seconds, so a long range needs little memory
PIECE_SECONDS = 30.0
_CODE = re.compile(r"#([0-9a-fA-F]{6})\b")
# How wide a bold letter is, as a share of the font size (a safe guess for Latin and Devanagari)
LETTER_WIDTH = 0.62


class Size(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    width: int = Field(ge=16)
    height: int = Field(ge=16)


class Small(Size):
    quality: int = Field(ge=30, le=100)
    most: int = Field(ge=1, le=10)


class ThumbSettings(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    look_every: float = Field(gt=0, le=10)
    edge_seconds: float = Field(ge=0)
    look_width: int = Field(ge=160)
    light_least: float = Field(ge=0, le=1)
    light_most: float = Field(ge=0, le=1)
    parts: int = Field(ge=1, le=10)
    pictures: Small
    size: Size
    cover_size: Size
    band_share: float = Field(gt=0, lt=1)
    band_alpha: float = Field(gt=0, le=1)
    most_words: int = Field(ge=1, le=10)
    text_size: float = Field(gt=0, lt=1)
    text_width: float = Field(gt=0, le=1)


def _data() -> dict[str, Any]:
    return json.loads(catalog_file("video", "thumbnail.json").read_text(encoding="utf-8"))


@cache
def thumb_settings() -> ThumbSettings:
    return ThumbSettings.model_validate(_data())


def thumb_data() -> dict[str, Any]:
    """The whole data file: the brief's field names and the lines of the card."""
    return _data()


@dataclass(frozen=True)
class Look:
    t: float
    source: str
    sharpness: float
    light: float
    # x, y, w, h as shares of the picture, or None
    face: tuple[float, float, float, float] | None


# --- 1. the candidates --------------------------------------------------------------------------


def measure(picture: Any, finder: FaceFinder | None) -> tuple[float, float, Any]:
    """Sharpness, light (0 to 1) and the largest face of one picture (shares of it, or None)."""
    import cv2

    grey = cv2.cvtColor(picture, cv2.COLOR_BGR2GRAY)
    sharpness = float(cv2.Laplacian(grey, cv2.CV_64F).var())
    light = float(grey.mean()) / 255
    face = None
    if finder is not None:
        found = finder(picture)
        if found:
            height, width = picture.shape[:2]
            x, y, w, h, _ = max(found, key=lambda each: each[2] * each[3] * each[4])
            face = (x / width, y / height, w / width, h / height)
    return round(sharpness, 2), round(light, 3), face


def spans_of(ranges: list[dict[str, Any]], edge: float) -> list[tuple[str, float, float]]:
    """The parts of the sources to look at: each range without ``edge`` seconds at each end."""
    found = []
    for each in ranges:
        start, end = float(each["start"]) + edge, float(each["end"]) - edge
        if end > start:
            found.append((str(each["source"]), round(start, 3), round(end, 3)))
    return found


def look_at(
    spans: list[tuple[str, float, float]],
    readers: dict[str, FrameReader],
    finder: FaceFinder | None,
    settings: ThumbSettings,
) -> list[Look]:
    """One look every ``look_every`` seconds inside each span, in the order of the spans."""
    looks: list[Look] = []
    every = settings.look_every
    for source, start, end in spans:
        piece = start
        while piece < end - 1e-6:
            stop = min(end, piece + PIECE_SECONDS)
            for t, picture in readers[source](piece, stop, every):
                sharpness, light, face = measure(picture, finder)
                looks.append(Look(round(t, 3), source, sharpness, light, face))
            piece = stop
    return looks


def dark_video(looks: list[Look], settings: ThumbSettings) -> bool:
    """True when no look of the video is lit as the settings ask."""
    return bool(looks) and not any(
        settings.light_least <= each.light <= settings.light_most for each in looks
    )


def choose(looks: list[Look], settings: ThumbSettings) -> tuple[list[Look], float]:
    """At most ``parts`` candidates, spread over the looks, and the median sharpness of all."""
    if not looks:
        return [], 0.0
    median = statistics.median(each.sharpness for each in looks)
    # The top half: above the median (all of the sharpest when every look is as sharp)
    bar = median if any(each.sharpness > median for each in looks) else median - 1
    sharp = [each for each in looks if each.sharpness > bar]
    good = [each for each in sharp if settings.light_least <= each.light <= settings.light_most]
    if not good and dark_video(looks, settings):
        good = sharp  # a dark video: the sharpest looks, and the page says so
    if any(each.face for each in good):
        good = [each for each in good if each.face]
    spot = {id(each): number for number, each in enumerate(looks)}
    best: dict[int, Look] = {}
    for each in good:
        part = spot[id(each)] * settings.parts // len(looks)
        if part not in best or each.sharpness > best[part].sharpness:
            best[part] = each
    chosen = [best[part] for part in sorted(best)][: settings.pictures.most]
    return chosen, round(median, 2)


def letterbox(picture: Any, width: int, height: int) -> Any:
    """The picture inside width x height, the rest black, nothing cut off."""
    import cv2
    import numpy as np

    have_h, have_w = picture.shape[:2]
    scale = min(width / have_w, height / have_h)
    new_w, new_h = max(1, round(have_w * scale)), max(1, round(have_h * scale))
    small = cv2.resize(picture, (new_w, new_h), interpolation=cv2.INTER_AREA)
    canvas = np.zeros((height, width, 3), np.uint8)
    left, top = (width - new_w) // 2, (height - new_h) // 2
    canvas[top : top + new_h, left : left + new_w] = small
    return canvas


def write_candidates(
    chosen: list[Look], readers: dict[str, FrameReader], folder: Path, settings: ThumbSettings
) -> list[dict[str, Any]]:
    """``C1.jpg`` ... in the folder, small, for a model to look at; and what is known of each."""
    import cv2

    folder.mkdir(parents=True, exist_ok=True)
    small = settings.pictures
    made = []
    for number, look in enumerate(chosen, 1):
        frames = readers[look.source](look.t, look.t + settings.look_every, settings.look_every)
        if not frames:
            continue
        name = f"C{number}.jpg"
        picture = letterbox(frames[0][1], small.width, small.height)
        cv2.imwrite(str(folder / name), picture, [cv2.IMWRITE_JPEG_QUALITY, small.quality])
        made.append(
            {
                "id": f"C{number}",
                "file": name,
                **asdict(look),
                "face": list(look.face) if look.face else None,
            }
        )
    return made


# --- 2. the picture -----------------------------------------------------------------------------


def colour_of(text: str | None) -> str:
    """The brand colour as RRGGBB: a code like "#E11D48" in the text, else the first colour name
    of the data file in it, else the default."""
    colours = json.loads(catalog_file("video", "colours.json").read_text(encoding="utf-8"))
    said = str(text or "")
    found = _CODE.search(said)
    if found:
        return found.group(1).upper()
    words = re.findall(r"[\w\u0900-\u097f]+", one_spelling(said))
    names = {one_spelling(name): code for name, code in colours["names"].items()}
    for word in words:
        if word in names:
            return names[word].upper()
    return str(colours["default"]).upper()


def text_colour(band: str) -> str:
    """White words on a dark band, black words on a light one."""
    red, green, blue = (int(band[n : n + 2], 16) / 255 for n in (0, 2, 4))
    return "111111" if 0.2126 * red + 0.7152 * green + 0.0722 * blue > 0.6 else "FFFFFF"


def words_of(text: str) -> list[str]:
    return str(text or "").split()


def font_size(text: str, size: tuple[int, int], settings: ThumbSettings) -> int:
    """As big as the setting allows, smaller when the words would not fit in the width."""
    width, height = size
    largest = min(width, height) * settings.text_size
    letters = max(1, len(" ".join(words_of(text))))
    fits = width * settings.text_width / (letters * LETTER_WIDTH)
    return max(12, int(min(largest, fits)))


def _even(number: float) -> int:
    return max(2, int(math.ceil(number / 2)) * 2)


def crop_box(
    source: tuple[int, int], size: tuple[int, int], face: list[float] | None
) -> tuple[int, int, int, int]:
    """The picture scaled to cover the size, and where the crop starts: centred on the face when
    one is known, else in the middle. (scaled width, scaled height, x, y)."""
    width, height = size
    scale = max(width / source[0], height / source[1])
    scaled_w = max(width, _even(source[0] * scale))
    scaled_h = max(height, _even(source[1] * scale))
    centre_x = (face[0] + face[2] / 2) if face else 0.5
    centre_y = (face[1] + face[3] / 2) if face else 0.5
    x = min(max(0, round(centre_x * scaled_w - width / 2)), scaled_w - width)
    y = min(max(0, round(centre_y * scaled_h - height / 2)), scaled_h - height)
    return scaled_w, scaled_h, x, y


def picture_filter(
    source: tuple[int, int],
    size: tuple[int, int],
    *,
    face: list[float] | None,
    colour: str,
    text_file: Path | None,
    font: Path | None,
    font_px: int,
    settings: ThumbSettings,
) -> str:
    from app.engine.tools.media.render import filter_path

    width, height = size
    scaled_w, scaled_h, x, y = crop_box(source, size, face)
    band_h = round(height * settings.band_share)
    band_y = height - band_h
    parts = [
        f"scale={scaled_w}:{scaled_h}",
        f"crop={width}:{height}:{x}:{y}",
        "setsar=1",
        f"drawbox=x=0:y={band_y}:w={width}:h={band_h}"
        f":color=0x{colour}@{settings.band_alpha}:t=fill",
    ]
    if text_file is not None and font is not None:
        parts.append(
            f"drawtext=fontfile={filter_path(font)}:textfile={filter_path(text_file)}"
            f":expansion=none:fontsize={font_px}:fontcolor=0x{text_colour(colour)}"
            f":x=(w-text_w)/2:y={band_y}+({band_h}-text_h)/2"
        )
    return ",".join(parts)


def make_picture(
    source: Path,
    t: float,
    target: Path,
    *,
    source_size: tuple[int, int],
    size: tuple[int, int],
    face: list[float] | None,
    colour: str,
    text: str,
    font: Path | None,
    work: Path,
    settings: ThumbSettings,
) -> dict[str, Any]:
    """The thumbnail as a JPEG: the frame at ``t``, the band, and at most the allowed words."""
    if len(words_of(text)) > settings.most_words:
        raise JobFailed(
            f"A thumbnail has at most {settings.most_words} words; "
            f"'{text}' has {len(words_of(text))}."
        )
    text_file = None
    font_px = 0
    if words_of(text):
        if font is None:
            raise JobFailed("No font was found, so the words cannot be drawn on the thumbnail.")
        text_file = work / "thumbnail.txt"
        text_file.write_text(" ".join(words_of(text)), encoding="utf-8")
        font_px = font_size(text, size, settings)
    graph = picture_filter(
        source_size,
        size,
        face=face,
        colour=colour,
        text_file=text_file,
        font=font,
        font_px=font_px,
        settings=settings,
    )
    try:
        ffmpeg.run_ffmpeg(
            [
                "-ss", f"{t:.3f}", "-i", str(source), "-frames:v", "1", "-vf", graph,
                "-q:v", "2", "-update", "1", str(target),
            ]
        )  # fmt: skip
    except ffmpeg.AppError as error:
        raise JobFailed(error.message) from error
    return {"width": size[0], "height": size[1], "font_px": font_px, "colour": colour}


# --- 3. the checks ------------------------------------------------------------------------------


def _line(key: str, ok: bool, reason: str) -> dict[str, Any]:
    return {"key": key, "ok": bool(ok), "reason": reason}


def check_picture(
    path: Path,
    size: tuple[int, int],
    text: str,
    sharpness: float,
    median: float,
    settings: ThumbSettings,
) -> list[dict[str, Any]]:
    """The size measured by ffprobe, the number of words, and a sharp frame."""
    try:
        found = ffmpeg.probe_json(path)
    except ffmpeg.AppError as error:
        raise JobFailed(error.message) from error
    video = next(
        (each for each in found.get("streams", []) if each.get("codec_type") == "video"), {}
    )
    have = (int(video.get("width") or 0), int(video.get("height") or 0))
    count = len(words_of(text))
    return [
        _line(
            "size",
            have == size,
            f"The picture is {have[0]}x{have[1]}; it must be {size[0]}x{size[1]}.",
        ),
        _line(
            "words",
            count <= settings.most_words,
            f"{count} words on the picture; at most {settings.most_words}.",
        ),
        _line(
            "sharp",
            sharpness >= median,
            f"The frame's sharpness is {sharpness:g}; half of the looks are at least {median:g}.",
        ),
    ]
