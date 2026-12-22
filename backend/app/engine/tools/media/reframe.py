"""Make a wide video narrow (S41-04): where to crop a 16:9 picture to 9:16. Code only, no AI.

Faces are looked for only inside the given spans, every ``look_every`` seconds. Shot changes come
from the difference of small grey frames. Each shot gets one crop: the median of the face centres.
Only when the face moves a lot inside a shot does the crop follow it, smoothed and with a speed
limit. With no face the crop stays in the centre, or the whole picture is fitted on a blurred
copy of itself (the setting ``no_face``).

The face finder is a function given in (``FaceFinder``), so the rules here are tested without a
model. All times are seconds of the source file; all places are pixels of the source file.
"""

from __future__ import annotations

import copy
import json
import statistics
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.engine.catalog.paths import catalog_file
from app.engine.tools.media import ffmpeg

# x, y, w, h, score, in the pixels of the picture that was looked at
Face = tuple[float, float, float, float, float]
FaceFinder = Callable[[Any], list[Face]]
# (start, end, every) -> [(t, picture)], pictures as BGR arrays
FrameReader = Callable[[float, float, float], list[tuple[float, Any]]]


class ReframeSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    look_every: float = Field(gt=0, le=5)
    no_face: Literal["centre", "blur"]
    detect_width: int = Field(ge=160)
    shot_width: int = Field(ge=32)
    score_at_least: float = Field(gt=0, le=1)
    face_height_at_least: float = Field(ge=0, lt=1)
    shot_change: float = Field(gt=0, le=255)
    refine_looks: int = Field(ge=0, le=20)
    same_face_area: float = Field(gt=0, le=1)
    face_seen_at_least: float = Field(ge=0, le=1)
    two_faces: Literal["centre", "blur"]
    two_faces_share: float = Field(gt=0, le=1)
    two_faces_apart: float = Field(gt=0)
    dead_zone: float = Field(ge=0)
    smooth_seconds: float = Field(ge=0)
    max_pan: float = Field(gt=0)
    key_every: float = Field(gt=0)
    max_keys: int = Field(ge=2)
    least_part: float = Field(ge=0)
    blur: int = Field(ge=1, le=60)


def clips_data() -> dict[str, Any]:
    return json.loads(catalog_file("video", "clips.json").read_text(encoding="utf-8"))


@cache
def reframe_settings() -> ReframeSettings:
    crop = json.loads(catalog_file("video", "reframe.json").read_text(encoding="utf-8"))["crop"]
    clips = clips_data()
    crop = {key: value for key, value in crop.items() if key != "about"}
    return ReframeSettings.model_validate(
        crop | {"look_every": clips["look_every"], "no_face": clips["no_face"]}
    )


# --- small helpers ----------------------------------------------------------------------------


def _even(number: float) -> int:
    return max(2, int(round(number / 2)) * 2)


def crop_size(width: int, height: int) -> tuple[int, int]:
    """The 9:16 window inside a picture: as high as the picture when it is wide."""
    crop_w = min(width, _even(height * 9 / 16))
    crop_h = min(height, _even(width * 16 / 9))
    return crop_w, crop_h


def is_upright(width: int, height: int) -> bool:
    """As narrow as 9:16 or narrower: nothing to crop."""
    return width * 16 <= height * 9


def _left_edge(centre: float, width: int, crop_w: int) -> int:
    """The crop's left edge for a centre: inside the picture, a whole, even number."""
    room = max(0, width - crop_w)
    edge = int(round(min(max(centre - crop_w / 2, 0), room) / 2)) * 2
    return edge - 2 if edge > room else edge


def _area(face: Face) -> float:
    return face[2] * face[3]


def _centre(face: Face) -> tuple[float, float]:
    return face[0] + face[2] / 2, face[1] + face[3] / 2


def _distance(one: tuple[float, float], other: tuple[float, float]) -> float:
    return (one[0] - other[0]) ** 2 + (one[1] - other[1]) ** 2


def _interp(t: float, times: list[float], values: list[float]) -> float:
    if t <= times[0]:
        return values[0]
    for number in range(1, len(times)):
        t0, t1 = times[number - 1], times[number]
        v0, v1 = values[number - 1], values[number]
        if t <= t1:
            return v0 + (v1 - v0) * (t - t0) / (t1 - t0) if t1 > t0 else v1
    return values[-1]


# --- what one look saw ------------------------------------------------------------------------


@dataclass
class Look:
    t: float
    # In source pixels, already filtered by score and size
    faces: list[Face] = field(default_factory=list)
    # A small grey copy of the picture, only to find shot changes
    grey: Any = None


def grey_small(picture: Any, width: int) -> Any:
    import cv2

    grey = cv2.cvtColor(picture, cv2.COLOR_BGR2GRAY)
    height = max(2, round(grey.shape[0] * width / grey.shape[1]))
    return cv2.resize(grey, (width, height), interpolation=cv2.INTER_AREA)


def difference(one: Any, other: Any) -> float:
    """The mean difference of two small grey pictures, 0 to 255."""
    import numpy as np

    if one is None or other is None:
        return 0.0
    return float(np.mean(np.abs(one.astype(np.int16) - other.astype(np.int16))))


def faces_in_source(
    found: list[Face], scale: float, source_h: int, settings: ReframeSettings
) -> list[Face]:
    """The faces of a small picture in source pixels, without weak or tiny ones."""
    kept = []
    for x, y, w, h, score in found:
        if score < settings.score_at_least:
            continue
        face = (x * scale, y * scale, w * scale, h * scale, score)
        if face[3] >= settings.face_height_at_least * source_h:
            kept.append(face)
    return kept


# --- shots ------------------------------------------------------------------------------------


def shot_changes(
    looks: list[Look],
    settings: ReframeSettings,
    refine: Callable[[float, float], list[tuple[float, Any]]] | None = None,
) -> list[float]:
    """The times of the shot changes between the looks of one span. ``refine(t0, t1)`` gives small
    grey pictures between two looks, to place a change more exactly (the biggest jump wins)."""
    changes: list[float] = []
    for before, after in zip(looks, looks[1:], strict=False):
        if difference(before.grey, after.grey) <= settings.shot_change:
            continue
        between = refine(before.t, after.t) if refine else []
        frames = [(before.t, before.grey)]
        frames += sorted((each for each in between if before.t < each[0] < after.t), key=_first)
        frames.append((after.t, after.grey))
        jumps = [difference(a[1], b[1]) for a, b in zip(frames, frames[1:], strict=False)]
        best = jumps.index(max(jumps))
        changes.append(round((frames[best][0] + frames[best + 1][0]) / 2, 3))
    return changes


def _first(pair: tuple[float, Any]) -> float:
    return pair[0]


def main_faces(looks: list[Look], settings: ReframeSettings) -> list[Face | None]:
    """The face the crop keeps in each look of a shot: first the largest (by area and score),
    then the one nearest the last, while it is big enough against the largest."""
    chosen: list[Face | None] = []
    last: tuple[float, float] | None = None
    for look in looks:
        if not look.faces:
            chosen.append(None)
            continue
        largest = max(look.faces, key=lambda face: _area(face) * face[4])
        pick = largest
        if last is not None:
            big = [f for f in look.faces if _area(f) >= settings.same_face_area * _area(largest)]
            pick = min(big, key=lambda face, near=last: _distance(_centre(face), near))
        chosen.append(pick)
        last = _centre(pick)
    return chosen


def plan_shot(
    start: float,
    end: float,
    looks: list[Look],
    size: tuple[int, int],
    settings: ReframeSettings,
) -> tuple[dict[str, Any], list[Face | None]]:
    """One shot's crop: fixed, follow, centre or blur. Returns the shot and its main faces."""
    width, height = size
    crop_w, _ = crop_size(width, height)
    mains = main_faces(looks, settings)
    seen = [(look, face) for look, face in zip(looks, mains, strict=True) if face is not None]
    share = len(seen) / len(looks) if looks else 0.0
    shot: dict[str, Any] = {"start": round(start, 3), "end": round(end, 3)}
    shot["faces_seen"] = round(share, 3)
    centre_x = _left_edge(width / 2, width, crop_w)

    def fallback(mode: str, why: str) -> dict[str, Any]:
        if mode == "blur":
            return shot | {"mode": "blur", "why": f"{why}, the whole picture on a blurred copy"}
        return shot | {"mode": "centre", "x": centre_x, "why": f"{why}, centre crop"}

    if not seen or share < settings.face_seen_at_least:
        return fallback(settings.no_face, "no face found"), mains

    pairs: list[tuple[Face, Face]] = []
    for look, face in seen:
        others = [
            other
            for other in look.faces
            if other is not face and _area(other) >= settings.two_faces_share * _area(face)
        ]
        if others:
            pairs.append((face, max(others, key=_area)))
    if pairs and len(pairs) >= len(seen) / 2:
        apart = statistics.median(abs(_centre(a)[0] - _centre(b)[0]) for a, b in pairs)
        if apart > settings.two_faces_apart * crop_w:
            return fallback(settings.two_faces, "two people far apart"), mains
        middle = statistics.median((_centre(a)[0] + _centre(b)[0]) / 2 for a, b in pairs)
        return shot | {
            "mode": "fixed",
            "x": _left_edge(middle, width, crop_w),
            "why": "two people, one crop with both",
        }, mains

    centres = [_centre(face)[0] for _, face in seen]
    if max(centres) - min(centres) <= settings.dead_zone * crop_w:
        return shot | {
            "mode": "fixed",
            "x": _left_edge(statistics.median(centres), width, crop_w),
            "why": "a face kept in a fixed crop",
        }, mains
    return shot | {
        "mode": "follow",
        "keys": follow_keys(start, end, [look.t for look, _ in seen], centres, size, settings),
        "why": "a face followed",
    }, mains


def follow_keys(
    start: float,
    end: float,
    times: list[float],
    centres: list[float],
    size: tuple[int, int],
    settings: ReframeSettings,
) -> list[list[float]]:
    """Key points [t, x] of a crop that follows: averaged over ``smooth_seconds``, never faster
    than ``max_pan`` crop widths a second, one key every ``key_every`` (at most ``max_keys``)."""
    width, height = size
    crop_w, _ = crop_size(width, height)
    half = settings.smooth_seconds / 2
    smooth = [
        statistics.fmean(c for t2, c in zip(times, centres, strict=True) if abs(t2 - t) <= half)
        for t in times
    ]
    fastest = settings.max_pan * crop_w
    limited = [smooth[0]]
    for number in range(1, len(smooth)):
        step = fastest * (times[number] - times[number - 1])
        limited.append(min(max(smooth[number], limited[-1] - step), limited[-1] + step))
    every = max(settings.key_every, (end - start) / (settings.max_keys - 1))
    moments = [start]
    while moments[-1] + every < end - 1e-6:
        moments.append(moments[-1] + every)
    moments.append(end)
    return [[round(t, 3), _left_edge(_interp(t, times, limited), width, crop_w)] for t in moments]


def make_plan(
    spans: list[tuple[float, float, list[Look], list[float]]],
    size: tuple[int, int],
    settings: ReframeSettings,
) -> dict[str, Any]:
    """The plan for one source: for each span (start, end, looks, shot changes) its shots."""
    width, height = size
    crop_w, crop_h = crop_size(width, height)
    shots: list[dict[str, Any]] = []
    looks_out: list[dict[str, Any]] = []
    for start, end, looks, changes in spans:
        edges = [start, *[c for c in sorted(changes) if start < c < end], end]
        for begin, finish in zip(edges, edges[1:], strict=False):
            inside = [look for look in looks if begin <= look.t < finish]
            shot, mains = plan_shot(begin, finish, inside, size, settings)
            shots.append(shot)
            for look, face in zip(inside, mains, strict=True):
                box = (
                    [round(face[0]), round(face[1]), round(face[2]), round(face[3])]
                    if face
                    else None
                )
                looks_out.append({"t": round(look.t, 3), "face": box})
    return {
        "version": 1,
        "source": [width, height],
        "size": [crop_w, crop_h],
        "upright": is_upright(width, height),
        "no_face": settings.no_face,
        "spans": [[round(start, 3), round(end, 3)] for start, end, _, _ in spans],
        "shots": shots,
        "looks": looks_out,
    }


def summary(plan: dict[str, Any]) -> dict[str, Any]:
    """What the job answers: the modes of the shots and the share of looks with a face."""
    modes: dict[str, int] = {}
    for shot in plan["shots"]:
        modes[shot["mode"]] = modes.get(shot["mode"], 0) + 1
    looks = plan["looks"]
    seen = sum(1 for each in looks if each["face"])
    return {
        "shots": len(plan["shots"]),
        "modes": modes,
        "face_share": round(seen / len(looks), 3) if looks else 0.0,
        "source": plan["source"],
        "size": plan["size"],
        "why": sorted({shot["why"] for shot in plan["shots"]}),
    }


# --- reading frames and finding faces ---------------------------------------------------------


def frame_reader(source: Path, size: tuple[int, int], width: int) -> FrameReader:
    """Pictures of a file, ``width`` wide, read by ffmpeg straight into memory (no files)."""
    import numpy as np

    frame_w = _even(width)
    frame_h = _even(frame_w * size[1] / size[0])

    def read(start: float, end: float, every: float) -> list[tuple[float, Any]]:
        length = end - start
        if length <= 0:
            return []
        command = [
            ffmpeg.ffmpeg_path(), "-hide_banner", "-nostdin", "-loglevel", "error",
            "-ss", f"{start:.3f}", "-t", f"{length:.3f}", "-i", str(source),
            "-vf", f"fps={1 / every:.6f},scale={frame_w}:{frame_h}",
            "-f", "rawvideo", "-pix_fmt", "bgr24", "-",
        ]  # fmt: skip
        done = subprocess.run(command, capture_output=True, timeout=3600, check=False)
        if done.returncode != 0:
            last = (done.stderr.decode("utf-8", "replace").strip().splitlines() or ["stopped"])[-1]
            raise ffmpeg.AppError(f"ffmpeg could not read the pictures: {last}")
        one = frame_w * frame_h * 3
        count = len(done.stdout) // one
        pictures = np.frombuffer(done.stdout[: count * one], np.uint8)
        pictures = pictures.reshape(count, frame_h, frame_w, 3)
        times = [start + number * every for number in range(count)]
        return [(t, pictures[n]) for n, t in enumerate(times) if t < end - 1e-6]

    return read


def yunet_finder(model: Path, settings: ReframeSettings) -> FaceFinder:
    """YuNet (OpenCV's face finder), loaded once. The model path comes only from
    ``machines.face_model_path()``."""
    import cv2

    finder = cv2.FaceDetectorYN.create(str(model), "", (320, 320), settings.score_at_least)

    def find(picture: Any) -> list[Face]:
        height, width = picture.shape[:2]
        finder.setInputSize((width, height))
        _, found = finder.detect(picture)
        if found is None:
            return []
        return [(float(r[0]), float(r[1]), float(r[2]), float(r[3]), float(r[-1])) for r in found]

    return find


def look_at(
    spans: list[tuple[float, float]],
    size: tuple[int, int],
    finder: FaceFinder,
    reader: FrameReader,
    settings: ReframeSettings,
) -> dict[str, Any]:
    """Look inside each span: faces every ``look_every`` seconds, shot changes, then the plan."""
    found: list[tuple[float, float, list[Look], list[float]]] = []
    for start, end in spans:
        looks: list[Look] = []
        for t, picture in reader(start, end, settings.look_every):
            scale = size[0] / picture.shape[1]
            faces = faces_in_source(finder(picture), scale, size[1], settings)
            looks.append(Look(t, faces, grey_small(picture, settings.shot_width)))

        def refine(t0: float, t1: float) -> list[tuple[float, Any]]:
            if not settings.refine_looks:
                return []
            every = (t1 - t0) / (settings.refine_looks + 1)
            pictures = reader(t0 + every, t1, every)
            return [(t, grey_small(p, settings.shot_width)) for t, p in pictures]

        found.append((start, end, looks, shot_changes(looks, settings, refine)))
    return make_plan(found, size, settings)


# --- into the ranges of an edit list ----------------------------------------------------------


def _segments(shot: dict[str, Any], start: float, end: float) -> list[dict[str, Any]]:
    """The crop of a shot between start and end, as steps or straight lines."""
    if shot["mode"] != "follow":
        return [{"start": round(start, 3), "end": round(end, 3), "x": int(shot["x"])}]
    times = [float(t) for t, _ in shot["keys"]]
    edges = [float(x) for _, x in shot["keys"]]
    cuts = [start, *[t for t in times if start < t < end], end]
    out = []
    for begin, finish in zip(cuts, cuts[1:], strict=False):
        x0 = int(round(_interp(begin, times, edges) / 2)) * 2
        x1 = int(round(_interp(finish, times, edges) / 2)) * 2
        segment: dict[str, Any] = {"start": round(begin, 3), "end": round(finish, 3), "x": x0}
        if x1 != x0:
            segment["to_x"] = x1
        out.append(segment)
    return out


def _render_mode(shot: dict[str, Any]) -> str:
    return "blur" if shot["mode"] == "blur" else "crop"


def range_parts(
    plan: dict[str, Any], start: float, end: float, least: float | None = None
) -> list[dict[str, Any]]:
    """The parts of one range: each with one way to show it (crop or blur). A part shorter than
    ``least_part`` takes the way of its neighbour."""
    width = plan["source"][0]
    crop_w = plan["size"][0]
    centre = {"mode": "centre", "x": _left_edge(width / 2, width, crop_w), "why": "no look here"}
    gap_shot = centre if plan["no_face"] == "centre" else {"mode": "blur", "why": "no look here"}
    pieces: list[tuple[float, float, dict[str, Any]]] = []
    cursor = start
    for shot in sorted(plan["shots"], key=lambda each: each["start"]):
        begin, finish = max(shot["start"], start), min(shot["end"], end)
        if finish <= begin:
            continue
        if begin > cursor + 1e-6:
            pieces.append((cursor, begin, gap_shot))
        pieces.append((max(begin, cursor), finish, shot))
        cursor = finish
    if cursor < end - 1e-6:
        pieces.append((cursor, end, gap_shot))

    parts: list[dict[str, Any]] = []
    for begin, finish, shot in pieces:
        mode = _render_mode(shot)
        why = {"start": round(begin, 3), "end": round(finish, 3), "mode": shot["mode"]}
        why["why"] = shot["why"]
        crop = _segments(shot, begin, finish) if mode == "crop" else []
        if parts and parts[-1]["mode"] == mode:
            parts[-1]["end"] = finish
            parts[-1]["crop"] += crop
            parts[-1]["shots"].append(why)
        else:
            parts.append(
                {"start": begin, "end": finish, "mode": mode, "crop": crop, "shots": [why]}
            )
    least = reframe_settings().least_part if least is None else least
    return _join_short(parts, plan, float(least))


def _join_short(
    parts: list[dict[str, Any]], plan: dict[str, Any], least: float
) -> list[dict[str, Any]]:
    width, crop_w = plan["source"][0], plan["size"][0]
    centre_x = _left_edge(width / 2, width, crop_w)
    while len(parts) > 1:
        short = next((n for n, p in enumerate(parts) if p["end"] - p["start"] < least), None)
        if short is None:
            break
        before = short > 0
        keep = parts[short - 1] if before else parts[1]
        gone = parts.pop(short)
        if keep["mode"] == "crop":
            filler: dict[str, Any] = {
                "start": round(gone["start"], 3),
                "end": round(gone["end"], 3),
            }
            if not keep["crop"]:
                filler["x"] = centre_x
            elif before:
                filler["x"] = keep["crop"][-1].get("to_x", keep["crop"][-1]["x"])
            else:
                filler["x"] = keep["crop"][0]["x"]
            keep["crop"] = [*keep["crop"], filler] if before else [filler, *keep["crop"]]
        keep["start"], keep["end"] = (
            min(keep["start"], gone["start"]),
            max(keep["end"], gone["end"]),
        )
        keep["shots"] = sorted(keep["shots"] + gone["shots"], key=lambda each: each["start"])
        at = next(n for n, each in enumerate(parts) if each is keep)
        if at + 1 < len(parts) and parts[at + 1]["mode"] == keep["mode"]:
            after = parts.pop(at + 1)
            keep["end"], keep["crop"] = after["end"], keep["crop"] + after["crop"]
            keep["shots"] += after["shots"]
    return parts


def _same_steps(crop: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Steps next to each other with the same place become one."""
    out: list[dict[str, Any]] = []
    for each in crop:
        if out and "to_x" not in out[-1] and "to_x" not in each and out[-1]["x"] == each["x"]:
            out[-1]["end"] = each["end"]
        else:
            out.append(dict(each))
    return out


def apply_plan(
    edit: dict[str, Any], plans: dict[str, dict[str, Any]], frame: dict[str, int]
) -> dict[str, Any]:
    """A copy of the edit list with ``frame`` and, on each range of a planned source, its
    ``reframe``. A range that holds a crop part and a blurred part is split there; output times
    stay continuous and the sound is not faded at such a split."""
    out = copy.deepcopy(edit)
    out["frame"] = {"width": int(frame["width"]), "height": int(frame["height"])}
    ranges: list[dict[str, Any]] = []
    for each in edit.get("ranges") or []:
        plan = plans.get(str(each["source"]))
        if plan is None or plan["upright"]:
            ranges.append(copy.deepcopy(each))
            continue
        start, end = float(each["start"]), float(each["end"])
        parts = range_parts(plan, start, end)
        for number, part in enumerate(parts):
            piece = copy.deepcopy(each)
            piece["start"], piece["end"] = round(part["start"], 3), round(part["end"], 3)
            if "out_start" in each:
                piece["out_start"] = round(float(each["out_start"]) + part["start"] - start, 3)
                piece["out_end"] = round(float(each["out_start"]) + part["end"] - start, 3)
            piece["zoom"] = False
            piece["reframe"] = {
                "mode": part["mode"],
                "size": list(plan["size"]),
                "crop": _same_steps(part["crop"]),
                "looks": [
                    look for look in plan["looks"] if part["start"] <= look["t"] < part["end"]
                ],
                "shots": part["shots"],
            }
            if number > 0:
                piece["split_before"] = True
            if number < len(parts) - 1:
                piece["split_after"] = True
            ranges.append(piece)
    out["ranges"] = ranges
    return out


# --- for the render ---------------------------------------------------------------------------


def crop_x(crop: list[dict[str, Any]], start: float) -> str:
    """The crop's left edge as an ffmpeg expression of ``t``, the time inside the piece (the
    piece starts at 0, ``start`` seconds into the source)."""

    def value(each: dict[str, Any]) -> str:
        if "to_x" not in each or int(each["to_x"]) == int(each["x"]):
            return str(int(each["x"]))
        begin, finish = float(each["start"]) - start, float(each["end"]) - start
        length = max(finish - begin, 1e-3)
        move = int(each["to_x"]) - int(each["x"])
        return f"{int(each['x'])}+({move})*(t-{begin:.3f})/{length:.3f}"

    ordered = sorted(crop, key=lambda each: float(each["start"]))
    text = value(ordered[-1])
    for each in reversed(ordered[:-1]):
        text = f"if(lt(t,{float(each['end']) - start:.3f}),{value(each)},{text})"
    return text
