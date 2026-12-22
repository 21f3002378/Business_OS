"""Big word-by-word captions as ASS subtitles (S41-05). Pure code: words in, text out.

The words come with their times in the output video. They are grouped into cards. One
``Dialogue`` line is made for each word of a card: the whole card is shown, and the word that is
being said has the highlight colour. libass burns the file into the picture (render.py).

The look is data (``catalog/video/caption_styles.json``), the safe area is data
(``catalog/video/safe_areas.json``). Code places the text inside the safe area."""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.engine.catalog.paths import catalog_file

SENTENCE_ENDS = (".", "?", "!", "\u0964")


def styles() -> dict[str, Any]:
    return json.loads(catalog_file("video", "caption_styles.json").read_text(encoding="utf-8"))


def safe_areas() -> dict[str, Any]:
    return json.loads(catalog_file("video", "safe_areas.json").read_text(encoding="utf-8"))


def safe_margins(platforms: list[str] | tuple[str, ...] | None) -> dict[str, float]:
    """The largest margin of each side over the platforms of the brief; ``default`` when none of
    them is known."""
    data = safe_areas()
    chosen = [data[each] for each in (platforms or []) if each in data and each != "default"]
    chosen = chosen or [data["default"]]
    return {
        side: max(float(each[side]) for each in chosen)
        for side in ("top", "bottom", "left", "right")
    }


@dataclass(frozen=True)
class Card:
    start: float
    end: float
    words: tuple[tuple[str, float, float], ...]

    @property
    def text(self) -> str:
        return " ".join(each[0] for each in self.words)


def make_cards(words: list[tuple[str, float, float]], style: dict[str, Any]) -> list[Card]:
    """Groups of at most ``max_words`` words and ``max_chars`` letters. A new card after a pause
    of ``break_gap`` seconds or more and after a sentence end. A card stays until the next one when
    the gap is under ``hold_gap`` (no flicker). No word is lost, the order is kept."""
    groups: list[list[tuple[str, float, float]]] = []
    for word in words:
        if groups:
            current = groups[-1]
            text = " ".join(each[0] for each in [*current, word])
            sentence_end = current[-1][0].endswith(SENTENCE_ENDS)
            gap = word[1] - current[-1][2] >= float(style["break_gap"])
            fits = len(current) < int(style["max_words"]) and len(text) <= int(
                style["max_chars"] * style["max_lines"]
            )
            if fits and not gap and not sentence_end:
                current.append(word)
                continue
        groups.append([word])
    cards = [Card(each[0][1], each[-1][2], tuple(each)) for each in groups]
    held: list[Card] = []
    for number, card in enumerate(cards):
        end = card.end
        if number + 1 < len(cards) and cards[number + 1].start - end < float(style["hold_gap"]):
            end = cards[number + 1].start
        held.append(Card(card.start, end, card.words))
    return held


def ass_colour(rgb: str, alpha: float = 0.0) -> str:
    """``RRGGBB`` to the ASS order ``&HAABBGGRR`` (alpha 0 is solid, 255 is clear)."""
    rgb = rgb.lstrip("#")
    red, green, blue = rgb[0:2], rgb[2:4], rgb[4:6]
    return f"&H{round(alpha * 255):02X}{blue}{green}{red}".upper()


def _stamp(seconds: float) -> str:
    centis = int(round(seconds * 100))
    hours, rest = divmod(centis, 360000)
    minutes, rest = divmod(rest, 6000)
    secs, cs = divmod(rest, 100)
    return f"{hours}:{minutes:02d}:{secs:02d}.{cs:02d}"


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "(").replace("}", ")").replace("\n", " ")


def _line(card: Card, current: int, style: dict[str, Any], start: float, end: float) -> str:
    colour = ass_colour(style["colour"])
    highlight = ass_colour(style["highlight"])
    parts = []
    for number, (text, _, _) in enumerate(card.words):
        shown = _escape(text.upper() if style.get("uppercase") else text)
        if number == current:
            parts.append(f"{{\\c{highlight}}}{shown}{{\\c{colour}}}")
        else:
            parts.append(shown)
    return f"Dialogue: 0,{_stamp(start)},{_stamp(end)},Big,,0,0,0,,{' '.join(parts)}"


def build_ass(
    words: list[tuple[str, float, float]],
    *,
    frame: tuple[int, int],
    margins: dict[str, float],
    families: dict[str, str],
    hook: dict[str, Any] | list[dict[str, Any]] | None = None,
    style_name: str = "big_word",
) -> str:
    """One ``.ass`` text: the word-by-word captions bottom-centre inside the safe area and the
    hook line top-centre for its first seconds. ``families`` maps ``caption`` and ``hook`` (the
    font families that libass is asked for, found by render.find_font)."""
    width, height = frame
    all_styles = styles()
    big, box = all_styles[style_name], all_styles["hook"]
    left, right = round(margins["left"] * width), round(margins["right"] * width)
    bottom, top = round(margins["bottom"] * height), round(margins["top"] * height)
    big_size = round(float(big["size"]) * height)
    hook_size = round(float(box["size"]) * height)
    hook_back = ass_colour(box["box"], 1 - float(box["box_alpha"]))
    lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {width}",
        f"PlayResY: {height}",
        "WrapStyle: 0",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,"
        "Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,"
        "Alignment,MarginL,MarginR,MarginV,Encoding",
        f"Style: Big,{families['caption']},{big_size},{ass_colour(big['colour'])},"
        f"{ass_colour(big['highlight'])},{ass_colour(big['outline_colour'])},&H00000000,"
        f"-1,0,0,0,100,100,0,0,1,{big['outline']},{big['shadow']},2,{left},{right},{bottom},1",
        f"Style: Hook,{families['hook']},{hook_size},{ass_colour(box['colour'])},"
        f"{ass_colour(box['colour'])},{hook_back},{hook_back},"
        f"-1,0,0,0,100,100,0,0,3,10,0,8,{left},{right},{top},1",
        "",
        "[Events]",
        "Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text",
    ]
    for line in [hook] if isinstance(hook, dict) else hook or []:
        if line.get("text"):
            lines.append(
                f"Dialogue: 1,{_stamp(float(line.get('start', 0.0)))},{_stamp(float(line['end']))},"
                f"Hook,,0,0,0,,{_escape(str(line['text']))}"
            )
    for card in make_cards(words, big):
        for number, (_, start, _) in enumerate(card.words):
            end = card.words[number + 1][1] if number + 1 < len(card.words) else card.end
            lines.append(_line(card, number, big, start, max(end, start + 0.05)))
    return "\n".join(lines) + "\n"


# --- Burning ----------------------------------------------------------------------------------

FONTSELECT = "fontselect:"


def prepare_burn(work: Path, ass_text: str, font_files: list[Path]) -> str:
    """Write ``captions.ass`` and copy the fonts into ``work/fonts``; give the ffmpeg filter that
    burns it. The filter is run from the folder ``work`` (relative names, no drive letters)."""
    (work / "captions.ass").write_text(ass_text, encoding="utf-8")
    folder = work / "fonts"
    folder.mkdir(exist_ok=True)
    for each in font_files:
        target = folder / each.name
        if not target.exists():
            shutil.copyfile(each, target)
    return "ass='captions.ass':fontsdir='fonts'"


def families_used(log: str) -> list[str]:
    """The font families that libass really used, from the ``fontselect:`` lines of a verbose
    ffmpeg log: ``fontselect: (Arial, 700, 0) -> Arial-BoldMT``; each is (asked) -> (found)."""
    found: list[str] = []
    for line in log.splitlines():
        if FONTSELECT not in line:
            continue
        got = line.split("->", 1)[-1].strip()
        if got and got not in found:
            found.append(got)
    return found


def replace_words(
    words: list[dict[str, Any]], old: str, new: str
) -> tuple[list[dict[str, Any]], bool]:
    """Typed correction of caption words: the run of words that reads ``old`` is replaced by the
    words of ``new``, which share the same time by their letters. No match: nothing changes."""
    old_words = old.split()
    new_words = new.split()
    if not old_words or not new_words:
        return words, False
    for at in range(len(words) - len(old_words) + 1):
        run = words[at : at + len(old_words)]
        if [str(each["text"]) for each in run] != old_words:
            continue
        start, end = float(run[0]["start"]), float(run[-1]["end"])
        total = sum(len(each) for each in new_words)
        cursor, made = start, []
        for each in new_words:
            span = (end - start) * len(each) / total
            made.append({**run[0], "text": each, "start": cursor, "end": cursor + span})
            cursor += span
        return [*words[:at], *made, *words[at + len(old_words) :]], True
    return words, False
