"""Checks by code on a rendered video (S39-06). No AI scores anything here.

``checklist`` gives one line for each check, ``{key, ok, reason}``, with the reason in a plain
sentence whether the line is green or red. A check that cannot be done says so in its reason; it
is never left out quietly.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any

from app.core.errors import AppError
from app.engine.tools.media import ffmpeg
from app.engine.tools.media.edit_list import EditSettings, edit_settings
from app.engine.tools.media.prepare import parse_loudness, parse_pauses
from app.engine.tools.media.settings import video_settings

LENGTH_TOLERANCE = 0.15
SHORTEST_PIECE = 0.4
LOUDNESS_TOLERANCE = 1.0
HIGHEST_PEAK = -1.0
LONGEST_BLACK = 0.5
# Silence may last this much longer than the longest pause the pace leaves
SILENCE_GRACE = 0.4
# A picture darker than this (0 to 1) counts as black
BLACK_PIXEL = 0.10
SHAPE_TOLERANCE = 0.02
# A cut this close to the edge of a word is on the edge, not inside
WORD_EDGE = 0.01

_BLACK = re.compile(r"black_start:\s*([\d.]+)\s+black_end:\s*([\d.]+)\s+black_duration:\s*([\d.]+)")


def _line(key: str, ok: bool, reason: str) -> dict[str, Any]:
    return {"key": key, "ok": bool(ok), "reason": reason}


def _clock(seconds: float) -> str:
    minutes, rest = divmod(max(0.0, seconds), 60)
    return f"{int(minutes):02d}:{rest:04.1f}"


# --- from the edit list -----------------------------------------------------------------------


def check_words(edit: dict[str, Any], words: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    """No range begins or ends inside a word of its source."""
    if not any(words.values()):
        return _line(
            "no_cut_in_word", True, "No words were found for the source, so this was not checked."
        )
    inside: list[str] = []
    for each in edit.get("ranges") or []:
        spoken = words.get(str(each["source"])) or []
        # An edge made by a camera switch inside one range is not a cut (S42-07)
        edges = [
            float(each[key])
            for key, joined in (("start", "split_before"), ("end", "split_after"))
            if not each.get(joined)
        ]
        for edge in edges:
            for word in spoken:
                if float(word["start"]) + WORD_EDGE < edge < float(word["end"]) - WORD_EDGE:
                    inside.append(f'{_clock(edge)} in "{str(word.get("text", "")).strip()}"')
                    break
    if inside:
        return _line("no_cut_in_word", False, "A cut is inside a word at " + ", ".join(inside[:5]))
    return _line("no_cut_in_word", True, "Every cut is between words.")


def _length(each: dict[str, Any]) -> float:
    return float(each["end"]) - float(each["start"])


def joined_pieces(ranges: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The ranges as the editor sees them: the parts that a camera switch split are one again."""
    joined: list[dict[str, Any]] = []
    for each in ranges:
        if joined and joined[-1].get("split_after") and each.get("split_before"):
            joined[-1] = {**joined[-1], "end": each["end"], "out_end": each["out_end"],
                          "split_after": each.get("split_after")}  # fmt: skip
        else:
            joined.append(each)
    return joined


def check_pieces(edit: dict[str, Any]) -> dict[str, Any]:
    """No piece is shorter than 0.4 seconds: a flash that the eye cannot follow."""
    pieces = joined_pieces(edit.get("ranges") or [])
    short = [each for each in pieces if _length(each) < SHORTEST_PIECE]
    if short:
        places = ", ".join(
            f"{_clock(float(each['out_start']))} ({_length(each):.2f} s)" for each in short[:5]
        )
        return _line(
            "pieces", False, f"A piece is shorter than {SHORTEST_PIECE} seconds at {places}."
        )
    count = len(pieces)
    return _line("pieces", True, f"All {count} pieces are at least {SHORTEST_PIECE} seconds.")


def simple_caption_line(
    edit: dict[str, Any], settings: EditSettings | None = None
) -> dict[str, Any]:
    """The simple-caption rule, unless the edit list has word-by-word cards (S41-11): cards are
    short by design, and the ``word_cards`` line judges them."""
    if edit.get("caption_style"):
        return _line("captions", True, "The captions are word-by-word cards, checked on their own.")
    return check_captions(edit, settings or edit_settings())


def check_captions(edit: dict[str, Any], settings: EditSettings) -> dict[str, Any]:
    """At most two lines of at most 42 characters, each shown one to seven seconds, in order."""
    captions = edit.get("captions") or []
    if not captions:
        return _line("captions", True, "No captions were asked for.")
    wrong: list[str] = []
    total = float(edit.get("total") or 0)
    previous_end = 0.0
    for number, each in enumerate(captions, start=1):
        lines = str(each["text"]).split("\n")
        start, end = float(each["start"]), float(each["end"])
        shown = end - start
        if len(lines) > settings.caption_lines:
            wrong.append(f"caption {number} has {len(lines)} lines")
        if any(len(line) > settings.caption_line_chars for line in lines):
            wrong.append(f"caption {number} has a line over {settings.caption_line_chars} letters")
        if (
            not settings.caption_min_seconds - 0.001
            <= shown
            <= settings.caption_max_seconds + 0.001
        ):
            wrong.append(f"caption {number} is shown {shown:.1f} s")
        if start < previous_end - 0.001:
            wrong.append(f"caption {number} starts before the one before it ends")
        if total and end > total + 0.05:
            wrong.append(f"caption {number} runs past the end")
        previous_end = end
    if wrong:
        return _line("captions", False, "; ".join(wrong[:5]).capitalize() + ".")
    return _line("captions", True, f"{len(captions)} captions, each well formed and timed.")


# --- from the file ----------------------------------------------------------------------------


def _probe(path: Path) -> tuple[dict[str, Any] | None, str | None]:
    try:
        found = ffmpeg.probe_json(path)
    except AppError as error:
        return None, error.message
    return found, None


def _scan(path: Path, longest_silence: float, has_audio: bool) -> str:
    """One pass of ffmpeg over the file: black pictures, silence and loudness at once."""
    noise = video_settings().pause_threshold_db
    args = ["-i", str(path), "-vf", f"blackdetect=d={LONGEST_BLACK}:pix_th={BLACK_PIXEL}"]
    if has_audio:
        args += ["-af", f"silencedetect=noise={noise}dB:d={longest_silence:.3f},ebur128=peak=true"]
    args += ["-f", "null", "-"]
    return ffmpeg.run_ffmpeg(args).stderr


def check_length(duration: float, edit: dict[str, Any], target: float | None) -> dict[str, Any]:
    if target:
        low, high = target * (1 - LENGTH_TOLERANCE), target * (1 + LENGTH_TOLERANCE)
        ok = low <= duration <= high
        return _line(
            "length",
            ok,
            f"The video is {duration:.1f} s; the target is {target:.0f} s "
            f"({low:.0f} to {high:.0f} s is fine).",
        )
    planned = float(edit.get("total") or 0)
    ok = abs(duration - planned) <= max(0.5, planned * 0.02)
    return _line(
        "length",
        ok,
        f"No length was ordered. The video is {duration:.1f} s and the edit list {planned:.1f} s.",
    )


def check_shape(
    width: int, height: int, shape: str | None, wanted_height: int | None
) -> dict[str, Any]:
    if not shape and not wanted_height:
        return _line("shape", True, f"No shape was ordered. The video is {width}x{height}.")
    wrong: list[str] = []
    if shape:
        try:
            across, up = (float(part) for part in re.split(r"[:x/]", shape.strip(), maxsplit=1))
            if abs(width / height - across / up) > SHAPE_TOLERANCE * across / up:
                wrong.append(f"the shape is not {shape}")
        except ValueError:
            wrong.append(f"the ordered shape {shape!r} is not a shape like 16:9")
    if wanted_height and height != int(wanted_height):
        wrong.append(f"the height is not {wanted_height}")
    if wrong:
        return _line("shape", False, f"The video is {width}x{height}: " + " and ".join(wrong) + ".")
    return _line("shape", True, f"The video is {width}x{height}, as ordered.")


def check_black(report: str) -> dict[str, Any]:
    found = [(float(a), float(c)) for a, _, c in _BLACK.findall(report)]
    if found:
        places = ", ".join(f"{_clock(start)} ({length:.1f} s)" for start, length in found[:5])
        return _line(
            "black", False, f"The picture is black for over {LONGEST_BLACK} s at {places}."
        )
    return _line("black", True, f"No black picture longer than {LONGEST_BLACK} s.")


def check_silence(report: str, duration: float, longest: float) -> dict[str, Any]:
    found = parse_pauses(report, duration)
    if found:
        places = ", ".join(
            f"{_clock(each['start'])} ({each['length']:.1f} s)" for each in found[:5]
        )
        return _line("silence", False, f"There is silence longer than {longest:.1f} s at {places}.")
    return _line("silence", True, f"No silence longer than {longest:.1f} s.")


def check_loudness(report: str, target: float) -> list[dict[str, Any]]:
    found = parse_loudness(report)
    level, peak = found["integrated_lufs"], found["true_peak_dbfs"]
    if level is None:
        loud = _line("loudness", False, "The loudness could not be measured.")
    else:
        ok = abs(level - target) <= LOUDNESS_TOLERANCE
        loud = _line(
            "loudness",
            ok,
            f"The loudness is {level:.1f} LUFS; the target is {target:.0f} LUFS "
            f"(plus or minus {LOUDNESS_TOLERANCE:.0f}).",
        )
    if peak is None:
        top = _line("true_peak", False, "The peaks could not be measured.")
    else:
        top = _line(
            "true_peak",
            peak <= HIGHEST_PEAK,
            f"The highest peak is {peak:.1f} dBTP; at most {HIGHEST_PEAK:.0f} is allowed.",
        )
    return [loud, top]


def check_talk(edit: dict[str, Any]) -> list[dict[str, Any]]:
    """The lines of a talk of several people: the camera shots, the chapters, who speaks and the
    cameras. Only when the edit list has ``talk`` (S42-07)."""
    talk = edit.get("talk")
    if not talk:
        return []
    lines: list[dict[str, Any]] = []
    ranges = edit.get("ranges") or []
    total = float(edit.get("total") or 0)
    if any(each.get("picture") for each in ranges):
        shots: list[list[Any]] = []
        for each in ranges:
            who = (each.get("picture") or {}).get("file_id")
            span = float(each["out_end"]) - float(each["out_start"])
            if shots and shots[-1][0] == who:
                shots[-1][2] += span
            else:
                shots.append([who, float(each["out_start"]), span])
        least = float(talk.get("switch_at_least") or 0)
        short = [each for each in shots[:-1] if each[2] < least - 0.05]
        lines.append(
            _line("camera_hold", False, f"A shot of {short[0][2]:.1f} s at {_clock(short[0][1])}.")
            if short
            else _line("camera_hold", True, f"{len(shots)} shots, none shorter than {least:g} s.")
        )
    sections = edit.get("sections") or []
    if sections and "start" in sections[0]:
        lines.append(_chapters_line(sections, total, talk))
    summary = talk.get("how")
    if summary:
        shares = ", ".join(
            f"{talk['names'].get(key, key)} {round(100 * share)}%"
            for key, share in (talk.get("shares") or {}).items()
        )
        if summary == "one voice":
            lines.append(
                _line("speakers", True, "One voice: one sound file, so nobody is told apart.")
            )
        else:
            overlap = float(talk.get("overlap_seconds") or 0)
            said = f"{summary}: {shares}" + (f"; two at once {overlap:.1f} s" if overlap else "")
            lines.append(_line("speakers", True, said))
    else:
        lines.append(_line("speakers", False, "Who speaks was not worked out."))
    if talk.get("cameras"):
        left = talk.get("cameras_left") or []
        said = f"{len(talk['cameras'])} cameras used, all in step with the sound."
        if left:
            said += f" Not used, not in step: {', '.join(left)}."
        lines.append(_line("cameras_in_step", True, said))
    return lines


def check_told(edit: dict[str, Any]) -> list[dict[str, Any]]:
    """The lines of a video told by a narrated voice: every line of the script is in the voice,
    and every piece has a picture of the right length. Only when the edit list has ``told``."""
    told = edit.get("told")
    if not told:
        return []
    lines: list[dict[str, Any]] = []
    ranges = edit.get("ranges") or []
    wanted = told.get("lines") or []
    inside = {str(each) for one in ranges for each in one.get("phrases") or []}
    missing = [each["id"] for each in wanted if each["id"] not in inside]
    not_checked = [each for each in wanted if each.get("heard") is None]
    low = [each for each in wanted if each.get("heard") is not None and each.get("low")]
    if missing:
        lines.append(
            _line("voice_lines", False, f"Line {', '.join(missing[:5])} is not in the voice.")
        )
    elif low:
        lines.append(_line("voice_lines", False, f"Line {low[0]['id']} was not heard well enough."))
    elif not_checked:
        lines.append(
            _line(
                "voice_lines",
                True,
                f"All {len(wanted)} lines are in the voice. {len(not_checked)} were not checked: "
                "this machine cannot write words.",
            )
        )
    else:
        lines.append(_line("voice_lines", True, f"All {len(wanted)} lines are in the voice."))
    limits = told.get("limits") or {}
    shot_least = float(limits.get("shot_least") or 0)
    photo_most = float(limits.get("photo_most") or 1e9)
    problem = None
    for number, each in enumerate(ranges, 1):
        seen = each.get("picture")
        span = _length(each)
        if not seen:
            problem = f"Piece {number} at {_clock(float(each['out_start']))} has no picture."
        elif seen.get("photo") and span > photo_most + 0.05:
            problem = f"A photo is held {span:.1f} s at {_clock(float(each['out_start']))}."
        elif not seen.get("photo") and span < shot_least - 0.05:
            problem = f"A clip is shown {span:.1f} s at {_clock(float(each['out_start']))}."
        if problem:
            break
    lines.append(
        _line("pictures", problem is None, problem or f"{len(ranges)} pieces, each with a picture.")
    )
    return lines


def _chapters_line(
    sections: list[dict[str, Any]], total: float, talk: dict[str, Any]
) -> dict[str, Any]:
    starts = [float(each["start"]) for each in sections]
    least = int(talk.get("chapters_least") or 1)
    shortest = float(talk.get("chapter_least_seconds") or 0)
    problem = None
    if starts[0] >= 1.0:  # code makes the first chapter start at 0:00 (edit_list.chapters)
        problem = "The first chapter does not start at 0:00."
    elif len(starts) < least:
        problem = f"There are {len(starts)} chapters; at least {least} are needed."
    elif starts != sorted(starts):
        problem = "The chapters are not in order."
    else:
        ends = [*starts[1:], total]
        for number, (begin, end) in enumerate(zip(starts, ends, strict=True), 1):
            if end - begin < shortest - 0.5:
                problem = f"Chapter {number} is {end - begin:.0f} s at {_clock(begin)}."
                break
        if problem is None and total - starts[-1] < 10:
            problem = f"The last chapter starts at {_clock(starts[-1])}, too close to the end."
    return _line("chapters", problem is None, problem or f"{len(starts)} chapters, in order.")


def checklist(
    path: Path,
    edit: dict[str, Any],
    *,
    words: dict[str, list[dict[str, Any]]] | None = None,
    target_seconds: float | None = None,
    shape: str | None = None,
    height: int | None = None,
    settings: EditSettings | None = None,
) -> list[dict[str, Any]]:
    """Every check on the rendered file ``path`` made from ``edit``, green or red with why."""
    settings = settings or edit_settings()
    pace = str(edit.get("pace") or "normal")
    longest = settings.longest_pause.get(pace, max(settings.longest_pause.values()))
    if edit.get("longest_pause") is not None:  # a list made for a talk says its own
        longest = float(edit["longest_pause"])
    from_list = [
        check_words(edit, words or {}),
        check_pieces(edit),
        simple_caption_line(edit, settings),
        *check_talk(edit),
        *check_told(edit),
    ]
    found, problem = _probe(path)
    streams = (found or {}).get("streams", [])
    video = next((each for each in streams if each.get("codec_type") == "video"), None)
    duration = float((found or {}).get("format", {}).get("duration") or 0)
    if found is None or video is None or duration <= 0:
        why = problem or "The file has no picture or no length."
        lines = [_line("plays", False, f"The file does not play: {why}")]
        for key in ("length", "loudness", "true_peak", "black", "silence", "shape"):
            lines.append(_line(key, False, "Not checked, because the file does not play."))
        return lines + from_list
    has_audio = any(each.get("codec_type") == "audio" for each in streams)
    plays = _line("plays", True, f"The file plays: {duration:.1f} s.")
    try:
        report = _scan(path, longest + SILENCE_GRACE, has_audio)
    except (AppError, subprocess.TimeoutExpired):
        report = None
    if report is None:
        scanned = [
            _line(key, False, "ffmpeg could not read the whole file.")
            for key in ("loudness", "true_peak", "black", "silence")
        ]
    elif not has_audio:
        scanned = [
            _line("loudness", False, "The video has no sound."),
            _line("true_peak", False, "The video has no sound."),
            check_black(report),
            _line("silence", False, "The video has no sound."),
        ]
    else:
        scanned = [
            *check_loudness(report, float(edit.get("loudness") or settings.loudness_lufs)),
            check_black(report),
            check_silence(report, duration, longest + SILENCE_GRACE),
        ]
    shaped = check_shape(int(video["width"]), int(video["height"]), shape, height)
    return [plays, check_length(duration, edit, target_seconds), *scanned, shaped, *from_list]
