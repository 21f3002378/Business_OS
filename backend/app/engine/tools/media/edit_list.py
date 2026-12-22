"""The edit list of a talking-head cut: code turns the kept phrases into times (S39-04).

Pure code, no ffmpeg and no model. From the words and phrases of one file, the ids that stay and
the sections, it gives the ranges to take from the source, with their times in the output, the
sections, the captions, and what the render adds (zoom, colour, music, a name line, loudness).

Rules that never bend: a range never begins or ends inside a word; the pause that is left is at
most the pace allows; a range is not shorter than the edge pads give it."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cache
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.engine.catalog.paths import catalog_file
from app.engine.tools.media.phrases import Phrase

PACES = ("tight", "normal", "relaxed")


class EditSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    pad_before: float = Field(ge=0)
    pad_after: float = Field(ge=0)
    merge_gap: float = Field(ge=0)
    fade_seconds: float = Field(ge=0)
    zoom_percent: float = Field(ge=0, le=30)
    longest_pause: dict[str, float]
    caption_line_chars: int = Field(ge=10)
    caption_lines: int = Field(ge=1, le=3)
    caption_min_seconds: float = Field(gt=0)
    caption_max_seconds: float = Field(gt=0)
    caption_break_gap: float = Field(gt=0)
    loudness_lufs: float
    music_volume: float = Field(gt=0, le=1)
    name_line_seconds: float = Field(gt=0)
    grades: dict[str, str]


@cache
def edit_settings() -> EditSettings:
    text = catalog_file("video", "edit.json").read_text(encoding="utf-8")
    return EditSettings.model_validate(json.loads(text))


@dataclass
class Word:
    text: str
    start: float
    end: float

    @classmethod
    def of(cls, raw: dict[str, Any]) -> Word:
        return cls(str(raw["text"]).strip(), float(raw["start"]), float(raw["end"]))


@dataclass
class _Range:
    start: float
    end: float
    # The first and the last word inside, never touched by the pads
    core_start: float
    core_end: float
    phrases: list[str]


def _words_of(phrase: Phrase, words: list[Word]) -> list[Word]:
    return [
        each
        for each in words
        if each.start >= phrase.start - 0.01 and each.end <= phrase.end + 0.01
    ]


def _bounded(
    start: float, end: float, core_start: float, core_end: float, words: list[Word]
) -> tuple[float, float]:
    """Pad a range, but not into a word that is not inside it."""
    low = max((w.end for w in words if w.end <= core_start - 0.0005), default=0.0)
    high = min((w.start for w in words if w.start >= core_end + 0.0005), default=float("inf"))
    return max(start, low), min(end, high)


def build(
    *,
    source: str,
    words: list[dict[str, Any]],
    phrases: list[Phrase],
    keep: list[str],
    sections: list[dict[str, Any]],
    pace: str = "normal",
    captions: str = "simple",
    burn: bool = False,
    zoom: str = "none",
    grade: str = "none",
    music: dict[str, Any] | None = None,
    name_line: str | None = None,
    settings: EditSettings | None = None,
    longest_pause: float | None = None,
    keep_spans: list[tuple[float, float]] | None = None,
) -> dict[str, Any]:
    """The edit list. ``keep`` are phrase ids; ``sections`` are {title, first, last} of them.

    ``longest_pause`` (seconds) replaces the pace's; it is written on the list so that the checks
    read the same number. ``keep_spans`` are times of the source where something is said that no
    phrase holds (a back-channel, the quieter of two who speak at once): a gap that holds one is
    never shortened."""
    settings = settings or edit_settings()
    if pace not in settings.longest_pause:
        raise ValueError(f"pace: one of {', '.join(settings.longest_pause)}.")
    if grade not in settings.grades:
        raise ValueError(f"grade: one of {', '.join(settings.grades)}.")
    longest = settings.longest_pause[pace] if longest_pause is None else longest_pause
    spans = sorted(keep_spans or [])
    all_words = sorted((Word.of(each) for each in words), key=lambda each: each.start)
    order = [each.id for each in phrases]
    by_id = {each.id: each for each in phrases}
    kept = [one for one in order if one in set(keep)]

    ranges: list[_Range] = []
    previous: str | None = None
    for one in kept:
        phrase = by_id[one]
        inside = _words_of(phrase, all_words)
        core_start = inside[0].start if inside else phrase.start
        core_end = inside[-1].end if inside else phrase.end
        start, end = _bounded(
            core_start - settings.pad_before,
            core_end + settings.pad_after,
            core_start,
            core_end,
            all_words,
        )
        follows = previous is not None and order.index(one) == order.index(previous) + 1
        if follows and ranges:
            last = ranges[-1]
            gap = core_start - last.core_end
            speech_between = any(a < core_start and b > last.core_end for a, b in spans)
            if gap <= longest or speech_between:
                # Speech that runs on, with a pause the pace allows: one range, nothing cut
                last.end, last.core_end = end, core_end
                last.phrases.append(one)
                previous = one
                continue
            # A long pause: the range ends and the next begins a half of the pause from the words
            last.end = min(last.end, last.core_end + longest / 2)
            start = max(start, core_start - longest / 2)
        elif ranges:
            last = ranges[-1]
            between = [w for w in all_words if last.end - 1e-6 <= w.start and w.end <= start + 1e-6]
            if start - last.end < settings.merge_gap and not between and start >= last.end:
                last.end, last.core_end = end, core_end
                last.phrases.append(one)
                previous = one
                continue
        ranges.append(_Range(start, end, core_start, core_end, [one]))
        previous = one

    out: list[dict[str, Any]] = []
    cursor = 0.0
    for number, each in enumerate(ranges):
        length = each.end - each.start
        out.append(
            {
                "source": source,
                "start": round(each.start, 3),
                "end": round(each.end, 3),
                "out_start": round(cursor, 3),
                "out_end": round(cursor + length, 3),
                "phrases": each.phrases,
                "zoom": bool(zoom == "some" and number % 2 == 1),
            }
        )
        cursor += length

    def out_time(seconds: float) -> float | None:
        for each in out:
            if each["start"] - 1e-6 <= seconds <= each["end"] + 1e-6:
                return each["out_start"] + (seconds - each["start"])
        return None

    out_sections = []
    for each in sections:
        first, last = by_id[each["first"]], by_id[each["last"]]
        begin = out_time(first.start) or 0.0
        finish = out_time(last.end)
        out_sections.append(
            {
                "title": each["title"],
                "first": each["first"],
                "last": each["last"],
                "start": round(begin, 3),
                "end": round(finish if finish is not None else cursor, 3),
            }
        )

    result: dict[str, Any] = {
        "version": 1,
        "source": source,
        "pace": pace,
        "ranges": out,
        "sections": out_sections,
        "captions": make_captions(all_words, out, settings) if captions != "none" else [],
        "burn": bool(burn and captions != "none"),
        "grade": grade,
        "grade_filter": settings.grades[grade],
        "zoom_percent": settings.zoom_percent,
        "fade_seconds": settings.fade_seconds,
        "overlays": (
            [{"text": name_line, "start": 0.0, "end": min(settings.name_line_seconds, cursor)}]
            if name_line
            else []
        ),
        "music": (
            {**music, "volume": settings.music_volume, "duck": True, "total": round(cursor, 3)}
            if music
            else None
        ),
        "loudness": settings.loudness_lufs,
        "total": round(cursor, 3),
    }
    if longest_pause is not None:
        result["longest_pause"] = longest_pause
    return result


def words_out(
    words: list[Word], ranges: list[dict[str, Any]]
) -> list[tuple[str, float, float, int]]:
    """The spoken words that stay, with their times in the output video and the number of the
    range they are in: (text, start, end, range)."""
    timed: list[tuple[str, float, float, int]] = []
    for number, each in enumerate(ranges):
        for word in words:
            middle = (word.start + word.end) / 2
            if each["start"] <= middle <= each["end"] and word.text:
                shift = each["out_start"] - each["start"]
                timed.append((word.text, word.start + shift, word.end + shift, number))
    return timed


def make_captions(
    words: list[Word], ranges: list[dict[str, Any]], settings: EditSettings
) -> list[dict[str, Any]]:
    """Caption blocks in output time: lines of at most N characters, at most M lines, each shown
    for at least one and at most seven seconds. A jump between ranges or a long gap starts one."""
    timed = words_out(words, ranges)
    limit = settings.caption_line_chars * settings.caption_lines
    blocks: list[list[tuple[str, float, float, int]]] = []
    for word in timed:
        if blocks:
            current = blocks[-1]
            text = " ".join(each[0] for each in current + [word])
            long = word[2] - current[0][1] > settings.caption_max_seconds
            gap = word[1] - current[-1][2] > settings.caption_break_gap
            # The words must also break into the allowed lines (82 letters can need three)
            fits = (
                len(text) <= limit and _lines(text, settings).count("\n") < settings.caption_lines
            )
            if fits and not long and not gap:
                current.append(word)
                continue
        blocks.append([word])
    captions: list[dict[str, Any]] = []
    for block in blocks:
        text = _lines(" ".join(each[0] for each in block), settings)
        start, end = block[0][1], block[-1][2]
        captions.append({"start": round(start, 3), "end": round(end, 3), "text": text})
    # Each stays up at least a second, but never over the next
    for number, each in enumerate(captions):
        wanted = each["start"] + settings.caption_min_seconds
        room = captions[number + 1]["start"] if number + 1 < len(captions) else float("inf")
        if each["end"] < wanted:
            each["end"] = round(min(wanted, room), 3)
        each["end"] = round(min(each["end"], each["start"] + settings.caption_max_seconds), 3)
    return captions


def captions_from_lines(
    lines: list[dict[str, Any]], settings: EditSettings
) -> list[dict[str, Any]]:
    """Caption blocks from written lines ``{text, start, end}`` in output time (a narrated video):
    each line is cut into blocks that fit the allowed lines, the line's time shared by letters.
    Every block stays inside its line, so no caption outlives the voice."""
    limit = settings.caption_line_chars * settings.caption_lines
    captions: list[dict[str, Any]] = []
    for line in lines:
        blocks: list[str] = []
        current = ""
        for word in str(line["text"]).split():
            trial = f"{current} {word}".strip()
            fits = (
                len(trial) <= limit and _lines(trial, settings).count("\n") < settings.caption_lines
            )
            if fits or not current:
                current = trial
            else:
                blocks.append(current)
                current = word
        if current:
            blocks.append(current)
        letters = sum(len(each) for each in blocks) or 1
        start, end = float(line["start"]), float(line["end"])
        at = start
        for number, block in enumerate(blocks):
            stop = end if number == len(blocks) - 1 else at + (end - start) * len(block) / letters
            captions.append(
                {"start": round(at, 3), "end": round(stop, 3), "text": _lines(block, settings)}
            )
            at = stop
    return captions


def _lines(text: str, settings: EditSettings) -> str:
    """Break one block into lines of at most the allowed characters, at the spaces."""
    width = settings.caption_line_chars
    if len(text) <= width:
        return text
    lines: list[str] = []
    current = ""
    for word in text.split():
        trial = f"{current} {word}".strip()
        if len(trial) > width and current:
            lines.append(current)
            current = word
        else:
            current = trial
    lines.append(current)
    if len(lines) == 2:
        # Even out two lines: move words from the longer to the shorter while it helps
        first, second = lines[0].split(), lines[1].split()
        while (
            len(first) > 1
            and len(" ".join(first[:-1])) >= len(" ".join([first[-1], *second])) - 1
            and len(" ".join([first[-1], *second])) <= width
        ):
            second.insert(0, first.pop())
        lines = [" ".join(first), " ".join(second)]
    return "\n".join(lines)


def _stamp(seconds: float) -> str:
    total = int(round(seconds * 1000))
    hours, rest = divmod(total, 3_600_000)
    minutes, rest = divmod(rest, 60_000)
    secs, millis = divmod(rest, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def to_srt(captions: list[dict[str, Any]]) -> str:
    blocks = [
        f"{number}\n{_stamp(each['start'])} --> {_stamp(each['end'])}\n{each['text']}\n"
        for number, each in enumerate(captions, start=1)
    ]
    return "\n".join(blocks)


def chapters(sections: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The chapter list from the sections: code takes the times. The first starts at 0."""
    made = [{"title": each["title"], "start": each["start"]} for each in sections]
    if made:
        made[0]["start"] = 0.0
    return made


# --- Short clips (S41-06) ----------------------------------------------------------------------


def build_clip(
    *,
    source: str,
    words: list[dict[str, Any]],
    phrases: list[Phrase],
    first: str,
    last: str,
    drop: list[str],
    title: str,
    hook: str | None,
    frame: tuple[int, int],
    margins: dict[str, float],
    caption_style: str | None,
    loudness: int,
    hook_seconds: float = 3.0,
    settings: EditSettings | None = None,
) -> dict[str, Any]:
    """The edit list of one clip: the parts from ``first`` to ``last`` without ``drop``, one
    section, the tight pace, no simple captions. Big word-by-word captions when ``caption_style``
    is given; the hook line for its first seconds; the frame and the safe area in pixels."""
    from app.engine.tools.media import captions_ass

    order = [each.id for each in phrases]
    if first not in order or last not in order or order.index(first) > order.index(last):
        raise ValueError("The clip's first and last parts are not in the talk.")
    dropped = set(drop)
    keep = [one for one in order[order.index(first) : order.index(last) + 1] if one not in dropped]
    built = build(
        source=source,
        words=words,
        phrases=phrases,
        keep=keep,
        sections=[{"title": title, "first": keep[0], "last": keep[-1]}],
        pace="tight",
        captions="none",
        settings=settings,
    )
    total = built["total"]
    width, height = frame
    built["frame"] = {"width": width, "height": height}
    built["safe_area"] = {
        "top": round(margins["top"] * height),
        "bottom": round(margins["bottom"] * height),
        "left": round(margins["left"] * width),
        "right": round(margins["right"] * width),
    }
    built["loudness"] = loudness
    if caption_style:
        spoken = [
            {"text": text, "start": round(start, 3), "end": round(end, 3)}
            for text, start, end, _ in words_out(
                sorted((Word.of(each) for each in words), key=lambda each: each.start),
                built["ranges"],
            )
        ]
        cards = captions_ass.make_cards(
            [(each["text"], each["start"], each["end"]) for each in spoken],
            captions_ass.styles()[caption_style],
        )
        built["caption_style"] = caption_style
        built["caption_words"] = spoken
        built["captions"] = [
            {"start": round(each.start, 3), "end": round(each.end, 3), "text": each.text}
            for each in cards
        ]
    if hook:
        built["hook"] = {"text": hook, "start": 0.0, "end": round(min(hook_seconds, total), 3)}
    return built


def join_clips(clips: list[dict[str, Any]]) -> dict[str, Any]:
    """One edit list of all clips one after the other: the review video. The ranges move on in
    output time, each clip is one section, the captions and the hooks move with it. It is a valid
    edit list, so ``render.render`` makes the review video and a second maps to a phrase as
    before."""
    if not clips:
        raise ValueError("There are no clips to join.")
    joined = {
        key: value
        for key, value in clips[0].items()
        if key
        not in ("ranges", "sections", "captions", "caption_words", "hook", "total", "overlays")
    }
    ranges: list[dict[str, Any]] = []
    sections: list[dict[str, Any]] = []
    captions: list[dict[str, Any]] = []
    spoken: list[dict[str, Any]] = []
    hooks: list[dict[str, Any]] = []
    offset = 0.0
    for clip in clips:
        for each in clip["ranges"]:
            ranges.append(
                {
                    **each,
                    "out_start": round(each["out_start"] + offset, 3),
                    "out_end": round(each["out_end"] + offset, 3),
                }
            )
        for each in clip.get("sections") or []:
            sections.append(
                {
                    **each,
                    "start": round(each["start"] + offset, 3),
                    "end": round(each["end"] + offset, 3),
                }
            )
        for key, target in (("captions", captions), ("caption_words", spoken)):
            for each in clip.get(key) or []:
                target.append(
                    {
                        **each,
                        "start": round(each["start"] + offset, 3),
                        "end": round(each["end"] + offset, 3),
                    }
                )
        if clip.get("hook"):
            hooks.append(
                {
                    **clip["hook"],
                    "start": round(clip["hook"]["start"] + offset, 3),
                    "end": round(clip["hook"]["end"] + offset, 3),
                }
            )
        offset += float(clip["total"])
    return {
        **joined,
        "ranges": ranges,
        "sections": sections,
        "captions": captions,
        "caption_words": spoken,
        "hooks": hooks,
        "overlays": [],
        "total": round(offset, 3),
    }
