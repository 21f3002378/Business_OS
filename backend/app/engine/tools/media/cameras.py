"""Which camera shows each moment of a talk of several people, and the edit list with it (S42-06).

Pure code, no ffmpeg and no model. The turns (who speaks when, on the main file's clock) are moved
into the time of the output; each moment wants the camera of its speaker, or the wide one for a
long overlap; a short shot is held, a wide shot comes now and then, and every switch lands on a
pause between words and on a whole frame. ``apply_cameras`` splits the ranges at the switches and
names the picture of each piece; the sound and the clock stay the main file's, so the review, the
word checks and the captions work as before.

A camera is a dict ``{file_id, who, starts_at, length, in_step, left_out}``: ``who`` is a name or
``wide``, ``starts_at`` the time of the main clock when the camera's second 0 happened, ``length``
its seconds. Speakers are keys (``T1``, ``speaker_0``); a map gives each key its name."""

from __future__ import annotations

import bisect
import copy
import math
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.engine.tools.media.edit_list import Word, chapters, words_out

WIDE = "wide"
REASONS = ("speaker", "overlap", "wide_every", "held", "no_camera")
# Around the time a wide shot is due, a long turn looks this far for a pause
WIDE_SEARCH_SECONDS = 5.0
# A chapter title over a still picture stays this long
TITLE_SECONDS = 4.0
# Output times are kept to the millisecond
_TOLERANCE = 1e-3


class CameraRules(BaseModel):
    """The five numbers of the camera rules. ``CameraRules.model_validate(settings,
    from_attributes=True)`` reads them from any settings object that has them."""

    model_config = ConfigDict(extra="ignore", frozen=True, from_attributes=True)

    switch_at_least: float = Field(gt=0)
    wide_every: float = Field(gt=0)
    wide_seconds: float = Field(gt=0)
    overlap_to_wide_after: float = Field(gt=0)
    snap_to_pause_within: float = Field(ge=0)


# --- times ------------------------------------------------------------------------------------


def turns_in_output_time(
    turns: list[dict[str, Any]], ranges: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Each turn cut to the kept ranges and moved by ``out_start - start``. Pieces of the same
    speaker (and the same others) that touch in the output become one."""
    ordered = sorted(turns, key=lambda each: float(each["start"]))
    out: list[dict[str, Any]] = []
    for each in ranges:
        start, end = float(each["start"]), float(each["end"])
        shift = float(each["out_start"]) - start
        for turn in ordered:
            left, right = max(start, float(turn["start"])), min(end, float(turn["end"]))
            if right - left <= 1e-6:
                continue
            piece = {
                "start": round(left + shift, 3),
                "end": round(right + shift, 3),
                "speaker": turn["speaker"],
                "with": list(turn.get("with") or []),
            }
            last = out[-1] if out else None
            if (
                last
                and last["speaker"] == piece["speaker"]
                and last["with"] == piece["with"]
                and abs(last["end"] - piece["start"]) <= 2 * _TOLERANCE
            ):
                last["end"] = piece["end"]
            else:
                out.append(piece)
    return out


def pauses_between_words(
    words: list[dict[str, Any]], ranges: list[dict[str, Any]], least: float = 0.05
) -> list[tuple[float, float]]:
    """The pauses between the spoken words that stay, in output time, at least ``least`` long."""
    timed = sorted(
        words_out(sorted((Word.of(each) for each in words), key=lambda w: w.start), ranges),
        key=lambda each: each[1],
    )
    return [
        (round(before[2], 3), round(after[1], 3))
        for before, after in zip(timed, timed[1:], strict=False)
        if after[1] - before[2] >= least
    ]


# --- the cameras ------------------------------------------------------------------------------


@dataclass
class _Camera:
    file_id: str
    who: str
    # The times of the output the recording covers, joined and in order
    spans: list[tuple[float, float]]
    lefts: list[float] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.lefts = [each[0] for each in self.spans]

    def covers(self, start: float, end: float) -> bool:
        number = bisect.bisect_right(self.lefts, start + _TOLERANCE) - 1
        if number < 0:
            return False
        left, right = self.spans[number]
        return left <= start + _TOLERANCE and end - _TOLERANCE <= right


def _camera(raw: dict[str, Any], ranges: list[dict[str, Any]] | None, total: float) -> _Camera:
    begin = float(raw.get("starts_at") or 0.0)
    length = raw.get("length")
    finish = begin + float(length) if length is not None else math.inf
    if ranges is None:
        found = [(max(0.0, begin), min(total, finish))]
    else:
        found = []
        for each in ranges:
            start, end = float(each["start"]), float(each["end"])
            left, right = max(start, begin), min(end, finish)
            if right - left > 1e-6:
                shift = float(each["out_start"]) - start
                found.append((left + shift, right + shift))
    spans: list[tuple[float, float]] = []
    for left, right in sorted(found):
        if spans and left - spans[-1][1] <= 2 * _TOLERANCE:
            spans[-1] = (spans[-1][0], max(spans[-1][1], right))
        elif right > left:
            spans.append((left, right))
    return _Camera(str(raw["file_id"]), str(raw.get("who") or "").strip().lower(), spans)


def _first(cameras: list[_Camera], start: float, end: float) -> _Camera | None:
    return next((each for each in cameras if each.covers(start, end)), None)


@dataclass
class _Shot:
    # Whole frames of the output; the last shot's end is the last (perhaps partial) frame
    start: int
    end: int
    camera: _Camera | None
    frames: dict[str, int] = field(default_factory=dict)

    @property
    def why(self) -> str:
        # The reason that holds the most frames; "held" only when nothing else is there
        return max(self.frames, key=lambda key: (key != "held", self.frames[key]), default="held")

    @property
    def key(self) -> str | None:
        return self.camera.file_id if self.camera else None


def _add(into: dict[str, int], more: dict[str, int]) -> None:
    for key, value in more.items():
        into[key] = into.get(key, 0) + value


def _merge_same(shots: list[_Shot]) -> list[_Shot]:
    out: list[_Shot] = []
    for shot in shots:
        if out and out[-1].key == shot.key:
            out[-1].end = shot.end
            _add(out[-1].frames, shot.frames)
        else:
            out.append(shot)
    return out


def _long_overlaps(pieces: list[dict[str, Any]], longer_than: float) -> list[bool]:
    """For each turn piece: is it part of an unbroken stretch of two or more at once that lasts
    longer than ``longer_than``?"""
    marks = [False] * len(pieces)
    number = 0
    while number < len(pieces):
        if not pieces[number]["with"]:
            number += 1
            continue
        last = number
        while (
            last + 1 < len(pieces)
            and pieces[last + 1]["with"]
            and pieces[last + 1]["start"] - pieces[last]["end"] <= 0.01
        ):
            last += 1
        if pieces[last]["end"] - pieces[number]["start"] > longer_than + 1e-9:
            for each in range(number, last + 1):
                marks[each] = True
        number = last + 1
    return marks


def choose_cameras(
    turns_out: list[dict[str, Any]],
    cameras: list[dict[str, Any]],
    total: float,
    rules: CameraRules,
    word_gaps: list[tuple[float, float]] | None = None,
    *,
    names: dict[str, str] | None = None,
    ranges: list[dict[str, Any]] | None = None,
    fps: float = 25.0,
) -> list[dict[str, Any]]:
    """The shot list ``[{start, end, camera, why}]`` in output time, from 0 to ``total``.

    ``turns_out`` come from ``turns_in_output_time``; ``names`` maps a speaker key to the name a
    camera's ``who`` holds; ``ranges`` (the edit list's) tell which output times each camera's
    recording covers (without them the output is on the main clock); ``word_gaps`` are the pauses
    between words in output time. A camera not in step or left out is never used; a moment no
    camera covers has ``camera`` None."""
    total = float(total)
    usable = [
        _camera(each, ranges, total)
        for each in cameras
        if each.get("in_step") and not each.get("left_out")
    ]
    if total <= 0 or not usable:
        return []
    count = max(1, math.ceil(total * fps - 1e-6))

    def at(frame: int) -> float:
        return min(frame / fps, total)

    wides = [each for each in usable if each.who == WIDE]
    names = names or {}
    own: dict[str, list[_Camera]] = {}
    for key in {each["speaker"] for each in turns_out}:
        name = str(names.get(key, key)).strip().lower()
        own[key] = [each for each in usable if each.who == name and name != WIDE]

    # 1. The wanted camera, frame by frame
    pieces = sorted(turns_out, key=lambda each: float(each["start"]))
    long_overlap = _long_overlaps(pieces, rules.overlap_to_wide_after)
    wanted: list[tuple[_Camera | None, str]] = []
    previous: _Camera | None = None
    number = 0
    for frame in range(count):
        start, end = at(frame), at(frame + 1)
        middle = (start + end) / 2
        while number < len(pieces) and float(pieces[number]["end"]) <= middle:
            number += 1
        inside = number < len(pieces) and float(pieces[number]["start"]) <= middle
        camera: _Camera | None = None
        why = "held"
        if inside:
            if long_overlap[number]:
                camera, why = _first(wides, start, end), "overlap"
            if camera is None:
                camera, why = _first(own[pieces[number]["speaker"]], start, end), "speaker"
            if camera is None:
                why = "no_camera"
                camera = _first(wides, start, end)
                if camera is None and previous is not None and previous.covers(start, end):
                    camera = previous
                camera = camera or _first(usable, start, end)
        elif previous is not None:
            # Silence: the camera before stays while its recording lasts
            camera = previous if previous.covers(start, end) else None
            camera = camera or _first(wides, start, end) or _first(usable, start, end)
        wanted.append((camera, why))
        if camera is not None:
            previous = camera
    # The silence before the first word takes the first camera chosen, where it can
    first = next((camera for camera, _ in wanted if camera is not None), None)
    for frame, (camera, why) in enumerate(wanted):
        if camera is not None:
            break
        start, end = at(frame), at(frame + 1)
        fill = first if first and first.covers(start, end) else None
        fill = fill or _first(wides, start, end) or _first(usable, start, end)
        wanted[frame] = (fill, why if fill else "no_camera")

    shots: list[_Shot] = []
    for frame, (camera, why) in enumerate(wanted):
        if shots and shots[-1].camera is camera:
            shots[-1].end = frame + 1
            _add(shots[-1].frames, {why: 1})
        else:
            shots.append(_Shot(frame, frame + 1, camera, {why: 1}))

    def length(shot: _Shot) -> float:
        return at(shot.end) - at(shot.start)

    def may_show(camera: _Camera | None, start: int, end: int) -> bool:
        return camera is not None and camera.covers(at(start), at(end))

    least = rules.switch_at_least
    shots = _hold(shots, least, length, may_show)
    if wides:
        shots = _wide_shots(shots, wides, rules, fps, at, length, word_gaps or [])
    if word_gaps and rules.snap_to_pause_within > 0:
        shots = _snap(shots, sorted(word_gaps), rules, fps, length, may_show)
    shots = _merge_same(shots)
    return [
        {
            "start": round(at(shot.start), 3),
            "end": round(at(shot.end), 3) if number + 1 < len(shots) else round(total, 3),
            "camera": shot.key,
            "why": shot.why,
        }
        for number, shot in enumerate(shots)
    ]


def _hold(
    shots: list[_Shot],
    least: float,
    length: Callable[[_Shot], float],
    may_show: Callable[[_Camera | None, int, int], bool],
) -> list[_Shot]:
    """A shot shorter than ``least`` joins the shot before it (the first joins the next), again
    until none is left. A neighbour whose camera does not cover that time cannot take it: then
    the short shot takes time from a neighbour that stays long enough."""
    shots = _merge_same(shots)
    stuck: set[int] = set()
    changed = True
    while changed and len(shots) > 1:
        changed = False
        for number, shot in enumerate(shots):
            if length(shot) >= least - 1e-9 or id(shot) in stuck:
                continue
            for other in [number - 1, number + 1] if number > 0 else [number + 1]:
                if not 0 <= other < len(shots):
                    continue
                taker = shots[other]
                if may_show(taker.camera, shot.start, shot.end):
                    taker.start, taker.end = min(taker.start, shot.start), max(taker.end, shot.end)
                    _add(taker.frames, {"held": sum(shot.frames.values())})
                    del shots[number]
                    changed = True
                    break
            if not changed:
                changed = _grow(shots, number, least, length, may_show)
                if not changed:
                    stuck.add(id(shot))
            if changed:
                # New neighbours: a shot that was stuck may be taken now
                shots = _merge_same(shots)
                stuck.clear()
                break
    return shots


def _grow(
    shots: list[_Shot],
    number: int,
    least: float,
    length: Callable[[_Shot], float],
    may_show: Callable[[_Camera | None, int, int], bool],
) -> bool:
    """A short shot that no neighbour can take grows into a neighbour that stays long enough."""
    shot = shots[number]
    for other in (number + 1, number - 1):
        if not 0 <= other < len(shots):
            continue
        neighbour = shots[other]
        need = 0
        while length(shot) < least - 1e-9 and length(neighbour) > least:
            if other > number:
                shot.end, neighbour.start = shot.end + 1, neighbour.start + 1
            else:
                shot.start, neighbour.end = shot.start - 1, neighbour.end - 1
            need += 1
        fine = (
            length(shot) >= least - 1e-9
            and length(neighbour) >= least - 1e-9
            and may_show(shot.camera, shot.start, shot.end)
        )
        if fine:
            return True
        # Give the frames back
        if other > number:
            shot.end, neighbour.start = shot.end - need, neighbour.start - need
        else:
            shot.start, neighbour.end = shot.start + need, neighbour.end + need
    return False


def _wide_shots(
    shots: list[_Shot],
    wides: list[_Camera],
    rules: CameraRules,
    fps: float,
    at: Callable[[int], float],
    length: Callable[[_Shot], float],
    gaps: list[tuple[float, float]],
) -> list[_Shot]:
    """When ``wide_every`` seconds have passed since the last wide shot, the next switch starts
    with ``wide_seconds`` of wide. In a long turn the wide shot goes to the longest pause within
    the search seconds of the time it is due. Every piece stays at least ``switch_at_least``."""
    least = rules.switch_at_least
    wide_frames = max(1, round(rules.wide_seconds * fps))
    shots = list(shots)
    last_wide = 0.0
    number = 0
    while number < len(shots):
        shot = shots[number]
        if shot.camera is not None and shot.camera.who == WIDE:
            last_wide = at(shot.end)
            number += 1
            continue
        due = last_wide + rules.wide_every
        cut: int | None = None
        if number > 0 and at(shot.start) >= due - 1e-9:
            cut = shot.start
        elif at(shot.start) < due < at(shot.end):
            switch_soon = number + 1 < len(shots) and at(shot.end) <= due + WIDE_SEARCH_SECONDS
            if not switch_soon:
                cut = _pause_point(shot, due, rules, fps, at, gaps)
        if cut is None:
            number += 1
            continue
        wide = _first(wides, at(cut), at(cut + wide_frames))
        before = at(cut) - at(shot.start)
        after = at(shot.end) - at(cut + wide_frames)
        if wide is None or (0 < before < least - 1e-9) or after < least - 1e-9:
            number += 1
            continue
        made: list[_Shot] = []
        if cut > shot.start:
            made.append(_Shot(shot.start, cut, shot.camera, dict(shot.frames)))
        made.append(_Shot(cut, cut + wide_frames, wide, {"wide_every": wide_frames}))
        made.append(_Shot(cut + wide_frames, shot.end, shot.camera, dict(shot.frames)))
        shots[number : number + 1] = made
        last_wide = at(cut + wide_frames)
        number += len(made) - 1
    return shots


def _pause_point(
    shot: _Shot,
    due: float,
    rules: CameraRules,
    fps: float,
    at: Callable[[int], float],
    gaps: list[tuple[float, float]],
) -> int | None:
    """The frame inside a long shot where a wide shot starts: the middle of the longest pause
    within the search seconds of ``due``, else ``due`` itself; None when it does not fit."""
    low = max(due - WIDE_SEARCH_SECONDS, at(shot.start) + rules.switch_at_least)
    high = min(
        due + WIDE_SEARCH_SECONDS, at(shot.end) - rules.wide_seconds - rules.switch_at_least
    )
    first, last = math.ceil(low * fps - 1e-6), math.floor(high * fps + 1e-6)
    if first > last:
        return None
    inside = [each for each in gaps if low <= (each[0] + each[1]) / 2 <= high]
    target = due
    if inside:
        longest = max(inside, key=lambda each: each[1] - each[0])
        target = (longest[0] + longest[1]) / 2
    return min(max(round(target * fps), first), last)


def _snap(
    shots: list[_Shot],
    gaps: list[tuple[float, float]],
    rules: CameraRules,
    fps: float,
    length: Callable[[_Shot], float],
    may_show: Callable[[_Camera | None, int, int], bool],
) -> list[_Shot]:
    """Each switch moves into a pause between words when one is within reach, on a whole frame,
    as long as both shots stay long enough and their cameras cover the new times."""
    reach = rules.snap_to_pause_within
    least = rules.switch_at_least
    ends = [each[1] for each in gaps]
    for number in range(1, len(shots)):
        before, after = shots[number - 1], shots[number]
        frame = after.start
        second = frame / fps
        first = bisect.bisect_left(ends, second - reach)
        best: int | None = None
        for left, right in gaps[first:]:
            if left > second + reach:
                break
            if left - 1e-9 <= second <= right + 1e-9:
                best = None
                break
            low, high = max(left, second - reach), min(right, second + reach)
            target = min(max((left + right) / 2, low), high)
            lowest, highest = math.ceil(low * fps - 1e-6), math.floor(high * fps + 1e-6)
            if lowest > highest:
                continue
            moved = min(max(round(target * fps), lowest), highest)
            if best is None or abs(moved - frame) < abs(best - frame):
                best = moved
        if best is None or best == frame:
            continue
        old = (length(before), length(after))
        before.end, after.start = best, best
        new = (length(before), length(after))
        short = any(n < least - 1e-9 and n < o for n, o in zip(new, old, strict=True))
        shown = may_show(before.camera, before.start, before.end) and may_show(
            after.camera, after.start, after.end
        )
        if short or not shown or before.start >= before.end or after.start >= after.end:
            before.end, after.start = frame, frame
    return shots


# --- into the edit list -----------------------------------------------------------------------


def apply_cameras(
    edit: dict[str, Any], shots: list[dict[str, Any]], cameras: list[dict[str, Any]]
) -> dict[str, Any]:
    """A new edit list: each range that crosses a switch is split there (output times stay
    continuous, ``split_before``/``split_after`` so the sound is not faded at the split), and each
    piece gets ``picture: {file_id, shift}``, the camera read at ``start + shift``. ``source``
    stays the main file. Without cameras or shots the edit list is given back as it is."""
    out = copy.deepcopy(edit)
    if not cameras or not shots:
        return out
    shifts = {str(each["file_id"]): -float(each.get("starts_at") or 0.0) for each in cameras}
    edges = sorted({float(each["start"]) for each in shots[1:]})
    starts = [float(each["start"]) for each in shots]
    ranges: list[dict[str, Any]] = []
    for each in edit.get("ranges") or []:
        out_start, out_end = float(each["out_start"]), float(each["out_end"])
        start = float(each["start"])
        cuts = [
            out_start,
            *(e for e in edges if out_start + _TOLERANCE / 2 < e < out_end - _TOLERANCE / 2),
            out_end,
        ]
        for number, (left, right) in enumerate(zip(cuts, cuts[1:], strict=False)):
            piece = copy.deepcopy(each)
            if len(cuts) > 2:
                piece["start"] = round(start + left - out_start, 3) if number else each["start"]
                piece["end"] = (
                    round(start + right - out_start, 3) if number < len(cuts) - 2 else each["end"]
                )
                piece["out_start"], piece["out_end"] = round(left, 3), round(right, 3)
                if number > 0:
                    piece["split_before"] = True
                if number < len(cuts) - 2:
                    piece["split_after"] = True
            shot = shots[max(0, bisect.bisect_right(starts, (left + right) / 2) - 1)]
            camera = shot.get("camera")
            if camera is not None:
                if str(camera) not in shifts:
                    raise ValueError(f"The shot list names a camera that is not given: {camera}.")
                piece["picture"] = {"file_id": str(camera), "shift": round(shifts[str(camera)], 3)}
            ranges.append(piece)
    out["ranges"] = ranges
    return out


def with_still(
    edit: dict[str, Any],
    colour: str,
    frame: tuple[int, int] | list[int],
    titles: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """A new edit list for sound without any picture: a still of one colour and size, and each
    chapter's title over it for its first seconds (the ``overlays``). ``titles`` are
    ``{title, start}`` in output time; by default the chapters of the edit's sections."""
    out = copy.deepcopy(edit)
    width, height = (int(each) for each in frame)
    out["still"] = {"colour": str(colour), "frame": [width, height]}
    total = float(out.get("total") or 0.0)
    chosen = titles if titles is not None else chapters(out.get("sections") or [])
    ordered = sorted(chosen, key=lambda each: float(each["start"]))
    overlays = list(out.get("overlays") or [])
    for number, each in enumerate(ordered):
        start = float(each["start"])
        end = start + TITLE_SECONDS
        if total > 0:
            end = min(end, total)
        if number + 1 < len(ordered):
            end = min(end, float(ordered[number + 1]["start"]))
        text = str(each.get("title") or "").strip()
        if text and end - start > 1e-6:
            overlays.append({"text": text, "start": round(start, 3), "end": round(end, 3)})
    out["overlays"] = overlays
    return out
