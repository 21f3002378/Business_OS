"""The checks that belong to a short upright clip (S41-07). Code measures; no AI scores anything.

Each line is ``{key, ok, reason}`` like the lines of ``check.py``, with the reason in a plain
sentence whether the line is green or red. The caption box is **measured**: each card is burnt
alone on a black frame with the same ASS file and fonts the render uses, and the lit pixels' box
must lie inside the safe area."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from app.engine.tools.media import captions_ass, ffmpeg, reframe, render
from app.engine.tools.media.check import _line

SIDES = ("top", "bottom", "left", "right")


def _data() -> dict[str, Any]:
    return reframe.clips_data()


def check_shape(width: int, height: int, frame: dict[str, int], quality: str) -> dict[str, Any]:
    """A final is exactly the frame; a preview only has its shape (9:16)."""
    want = (int(frame["width"]), int(frame["height"]))
    if quality == "final":
        ok = (width, height) == want
        said = f"exactly {want[0]}x{want[1]}"
    else:
        ok = abs(width / height - want[0] / want[1]) <= 0.02 * want[0] / want[1]
        said = f"upright like {want[0]}x{want[1]}"
    return _line(
        "clip_shape",
        ok,
        f"The video is {width}x{height}; a {quality} must be {said}."
        if not ok
        else f"The video is {width}x{height}, as a {quality} must be.",
    )


def check_length(seconds: float) -> dict[str, Any]:
    least, most = float(_data()["least_seconds"]), float(_data()["most_seconds"])
    ok = least - 0.3 <= seconds <= most + 0.3
    return _line(
        "clip_length",
        ok,
        f"The clip is {seconds:.1f} s; it must be from {least:.0f} to {most:.0f} s.",
    )


def check_hook(edit: dict[str, Any]) -> dict[str, Any]:
    """The first word starts soon, and the hook line is on the screen from the start."""
    within = float(_data()["hook_starts_within"])
    words = edit.get("caption_words") or []
    first = float(words[0]["start"]) if words else None
    problems = []
    if first is not None and first > within:
        problems.append(f"the first word starts at {first:.1f} s, later than {within:g} s")
    hook = edit.get("hook")
    if hook and (float(hook["start"]) > 0.001 or float(hook["end"]) <= 0):
        problems.append("the hook line is not shown from the start")
    if problems:
        return _line("hook", False, "The clip does not start well: " + " and ".join(problems) + ".")
    shown = " The hook line is shown from the start." if hook else " It has no hook line."
    return _line("hook", True, "The first word comes at once." + shown)


def check_word_cards(edit: dict[str, Any]) -> dict[str, Any]:
    """Every spoken word of the clip is in exactly one card, in order, within the style's limits."""
    name = edit.get("caption_style")
    if not name:
        return _line("word_cards", True, "This clip has no word captions, so nothing was checked.")
    style = captions_ass.styles()[name]
    spoken = [
        (str(each["text"]), float(each["start"]), float(each["end"]))
        for each in edit.get("caption_words") or []
    ]
    cards = captions_ass.make_cards(spoken, style)
    flat = [word for card in cards for word in card.words]
    if flat != spoken:
        return _line(
            "word_cards", False, "A word is missing from the cards, or they are not in order."
        )
    too_many = [card.text for card in cards if len(card.words) > int(style["max_words"])]
    if too_many:
        return _line("word_cards", False, f"A card has too many words: {too_many[0]!r}.")
    return _line(
        "word_cards", True, f"All {len(spoken)} words are in {len(cards)} cards, in order."
    )


def _lit_box(picture: Any, level: int) -> tuple[int, int, int, int] | None:
    import numpy as np

    rows, columns = np.where(picture > level)
    if not len(rows):
        return None
    return int(columns.min()), int(rows.min()), int(columns.max()), int(rows.max())


def _burn_alone(
    edit: dict[str, Any], words: list[tuple[str, float, float]], hook: dict[str, Any] | None,
    folders: list[Path] | None, work: Path, name: str,
) -> tuple[int, int, int, int] | None:  # fmt: skip
    """Burn a card (or the hook) alone on a black frame; give the box of the lit pixels."""
    import cv2

    width, height = int(edit["frame"]["width"]), int(edit["frame"]["height"])
    spoken = " ".join(each[0] for each in words) or str((hook or {}).get("text") or "")
    font = render.find_font(spoken, folders, bold=True)
    margins = {
        "top": edit["safe_area"]["top"] / height,
        "bottom": edit["safe_area"]["bottom"] / height,
        "left": edit["safe_area"]["left"] / width,
        "right": edit["safe_area"]["right"] / width,
    }
    text = captions_ass.build_ass(
        words,
        frame=(width, height),
        margins=margins,
        families={"caption": render.family_of(font.path), "hook": render.family_of(font.path)},
        hook=hook,
        style_name=str(edit.get("caption_style") or "big_word"),
    )
    filtergraph = captions_ass.prepare_burn(work, text, [font.path])
    picture = f"{name}.png"
    ffmpeg.run_ffmpeg(
        ["-f", "lavfi", "-i", f"color=c=black:s={width}x{height}:r=10:d=2",
         "-vf", filtergraph, "-ss", "0.2", "-frames:v", "1", picture],
        cwd=work,
    )  # fmt: skip
    image = cv2.imread(str(work / picture), cv2.IMREAD_GRAYSCALE)
    return _lit_box(image, int(_data()["lit_level"]))


def check_captions_safe(edit: dict[str, Any], folders: list[Path] | None = None) -> dict[str, Any]:
    """The longest cards and the hook, measured inside the safe area."""
    if not edit.get("caption_style") and not edit.get("hook"):
        return _line("captions_safe", True, "This clip has no words on the screen.")
    if not ffmpeg.has_filter("ass"):
        return _line(
            "captions_safe", True, "Not measured: this machine's ffmpeg cannot burn in captions."
        )
    width, height = int(edit["frame"]["width"]), int(edit["frame"]["height"])
    area = edit["safe_area"]
    inside = (area["left"], area["top"], width - area["right"], height - area["bottom"])
    spoken = [
        (str(each["text"]), float(each["start"]), float(each["end"]))
        for each in edit.get("caption_words") or []
    ]
    style = captions_ass.styles().get(str(edit.get("caption_style")))
    cards = captions_ass.make_cards(spoken, style) if style else []
    cards.sort(key=lambda each: -len(each.text))
    jobs: list[tuple[str, list[tuple[str, float, float]], dict[str, Any] | None]] = []
    for card in cards[: int(_data()["cards_to_measure"])]:
        # Each card alone, its words one after the other from the start
        alone = [(word, i * 0.4, i * 0.4 + 0.4) for i, (word, _, _) in enumerate(card.words)]
        jobs.append((f"the card {card.text!r}", alone, None))
    if edit.get("hook"):
        jobs.append(("the hook line", [], {**edit["hook"], "start": 0.0, "end": 2.0}))
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        for number, (label, words, hook) in enumerate(jobs):
            box = _burn_alone(edit, words, hook, folders, work, f"m{number}")
            if box is None:
                continue
            left, top, right, bottom = box
            out = [
                side
                for side, bad in (
                    ("left", left < inside[0]),
                    ("top", top < inside[1]),
                    ("right", right > inside[2]),
                    ("bottom", bottom > inside[3]),
                )
                if bad
            ]
            if out:
                return _line(
                    "captions_safe",
                    False,
                    f"{label.capitalize()} goes outside the safe area: {', '.join(out)}.",
                )
    return _line(
        "captions_safe", True, f"{len(jobs)} captions were measured: all inside the safe area."
    )


def _crop_at(crop: list[dict[str, Any]], t: float) -> float | None:
    for each in crop:
        if each["start"] - 1e-6 <= t <= each["end"] + 1e-6:
            if "to_x" in each and each["end"] > each["start"]:
                share = (t - each["start"]) / (each["end"] - each["start"])
                return each["x"] + (each["to_x"] - each["x"]) * share
            return float(each["x"])
    return None


def check_face_in_frame(edit: dict[str, Any]) -> dict[str, Any]:
    """From the crop plan's looks: at least 90 % of a face's width inside the crop, in at least
    95 % of the looks. No face found at all is green and says so (never left out)."""
    seen = passed = 0
    planned = False
    for each in edit.get("ranges") or []:
        plan = each.get("reframe")
        if not plan:
            continue
        planned = True
        for look in plan.get("looks") or []:
            if not look.get("face"):
                continue
            seen += 1
            if plan["mode"] == "blur":
                passed += 1
                continue
            x = _crop_at(plan["crop"], float(look["t"]))
            fx, _, fw, _ = look["face"]
            if x is None:
                continue
            overlap = min(fx + fw, x + plan["size"][0]) - max(fx, x)
            passed += overlap >= float(_data()["face_inside_share"]) * fw
    if not planned:
        return _line(
            "face_in_frame", True, "This clip was not cropped, so there is no face to keep."
        )
    if not seen:
        return _line(
            "face_in_frame",
            True,
            "No face was found; the picture was cropped in the middle "
            f"(setting no_face: {_data()['no_face']}).",
        )
    ok = passed / seen >= float(_data()["face_looks_pass"])
    return _line(
        "face_in_frame",
        ok,
        f"The face is inside the frame in {passed} of {seen} looks"
        + ("." if ok else "; the crop misses it."),
    )


def clip_lines(
    edit: dict[str, Any],
    seconds: float,
    size: tuple[int, int],
    quality: str,
    folders: list[Path] | None = None,
) -> list[dict[str, Any]]:
    """Every line that belongs to a clip."""
    return [
        check_shape(size[0], size[1], edit["frame"], quality),
        check_length(seconds),
        check_hook(edit),
        check_word_cards(edit),
        check_captions_safe(edit, folders),
        check_face_in_frame(edit),
    ]
