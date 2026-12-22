"""The phrase list: the words of a talk cut into numbered phrases, with marks.

The idea follows video-use's ``pack_transcripts.py`` (MIT); this code is written by us (see
THIRD_PARTY_NOTICES.md). The model reads the compact form, one line a phrase. Code makes the
marks; no model decides them (D31). The text of a private phrase never goes into the compact
form (D68).
"""

from __future__ import annotations

import json
import re
import uuid
from dataclasses import asdict, dataclass, field
from difflib import SequenceMatcher
from functools import cache
from typing import Any

from sqlalchemy import select

from app.core.transaction import transaction
from app.engine.catalog.paths import catalog_file
from app.engine.tools.jobs import JobFailed
from app.engine.tools.media import store
from app.engine.tools.media.settings import VideoSettings, video_settings
from app.extensions import db
from app.models.media import MediaFile, MediaTranscript

# The files of a thing in this order of their roles: the talk first
ROLE_ORDER = ("main", "extra", "voice", "track", "camera", "music", "other", "logo", "unknown")


@cache
def _data() -> dict[str, Any]:
    return json.loads(catalog_file("video", "private_patterns.json").read_text("utf-8"))


@dataclass
class Phrase:
    id: str
    file_id: str
    start: float
    end: float
    text: str
    speaker: str | None = None
    pause_before: float | None = None
    marks: dict[str, Any] = field(default_factory=dict)


def private_kinds(text: str) -> list[str]:
    """What kinds of private numbers and addresses the text holds, from the data file."""
    data = _data()
    found = [
        each["kind"] for each in data["patterns"] if re.search(each["regex"], text, re.IGNORECASE)
    ]
    # Numbers said as words, "nine eight seven six five ..."
    digits = data["digit_words"]
    run = best = 0
    for token in re.findall(r"[a-z]+", text.lower()):
        run = run + 1 if token in digits else 0
        best = max(best, run)
    if best >= data["spoken_digits_at_least"] and "phone" not in found:
        found.append("phone")
    return found


def _split(words: list[dict[str, Any]], gap: float) -> list[list[dict[str, Any]]]:
    """A new phrase after a pause of ``gap`` seconds or more, or when another person speaks."""
    groups: list[list[dict[str, Any]]] = []
    for word in sorted(words, key=lambda each: each["start"]):
        if groups:
            last = groups[-1][-1]
            if word["start"] - last["end"] < gap and word.get("speaker") == last.get("speaker"):
                groups[-1].append(word)
                continue
        groups.append([word])
    return groups


def _first_words(text: str, count: int) -> str:
    return " ".join(re.findall(r"\w+", text.lower())[:count])


def build(
    files: list[tuple[str, str, list[dict[str, Any]], str | None]],
    wanted: VideoSettings | None = None,
) -> dict[str, list[Phrase]]:
    """``files`` is (file id, language, words) in the order of their roles. The answer has the
    phrases of each file, numbered P001, P002, ... across all of them."""
    wanted = wanted or video_settings()
    fillers = _data()["fillers"]
    everything: list[Phrase] = []
    made: dict[str, list[Phrase]] = {}
    for file_id, _role, words, language in files:
        mine: list[Phrase] = []
        previous_end = None
        for group in _split(words, wanted.phrase_split_seconds):
            text = " ".join(each["text"] for each in group)
            number = len(everything) + len(mine) + 1
            phrase = Phrase(
                id=f"P{number:03d}",
                file_id=file_id,
                start=group[0]["start"],
                end=group[-1]["end"],
                text=text,
                speaker=group[0].get("speaker"),
                pause_before=None
                if previous_end is None
                else round(group[0]["start"] - previous_end, 2),
            )
            previous_end = phrase.end
            known = [each["confidence"] for each in group if each.get("confidence") is not None]
            if known and sum(known) / len(known) < wanted.unsure_below:
                phrase.marks["unsure"] = True
            if kinds := private_kinds(text):
                phrase.marks["private"] = kinds
            kept = set(fillers.get((language or "en")[:2], fillers["en"]))
            if any(re.sub(r"\W", "", each["text"].lower()) in kept for each in group):
                phrase.marks["filler"] = True
            mine.append(phrase)
        made[file_id] = mine
        everything += mine
    _mark_repeats(everything, wanted)
    return made


def _mark_repeats(phrases: list[Phrase], wanted: VideoSettings) -> None:
    """A phrase that begins like one of the three before it is likely a retake."""
    for index, phrase in enumerate(phrases):
        mine = _first_words(phrase.text, wanted.repeat_words)
        if not mine:
            continue
        for earlier in phrases[max(0, index - wanted.repeat_look_back) : index]:
            ratio = SequenceMatcher(None, mine, _first_words(earlier.text, wanted.repeat_words))
            if ratio.ratio() >= wanted.repeat_ratio:
                phrase.marks["repeat_of"] = earlier.id
                break


def _clock(seconds: float) -> str:
    minutes, rest = divmod(seconds, 60)
    return f"{int(minutes):02d}:{rest:04.1f}"


def compact(phrases: list[Phrase], *, pause_marked_from: float = 1.0) -> str:
    """One line a phrase: ``P012 01:02.4–01:05.9 [repeat of P010] And today we talk about…``."""
    lines = []
    for phrase in phrases:
        marks = []
        if phrase.pause_before and phrase.pause_before >= pause_marked_from:
            marks.append(f"[pause {phrase.pause_before:g}s]")
        if "repeat_of" in phrase.marks:
            marks.append(f"[repeat of {phrase.marks['repeat_of']}]")
        if "unsure" in phrase.marks:
            marks.append("[unsure]")
        if "filler" in phrase.marks:
            marks.append("[filler]")
        private = phrase.marks.get("private")
        if private:
            marks.append(f"[private: {', '.join(private)}]")
        text = "(hidden)" if private else phrase.text
        body = " ".join([*marks, text])
        lines.append(f"{phrase.id} {_clock(phrase.start)}–{_clock(phrase.end)} {body}")
    return "\n".join(lines)


# --- The job ----------------------------------------------------------------------------------


def _by_role(company_id: uuid.UUID, file: MediaFile) -> list[tuple[MediaFile, MediaTranscript]]:
    siblings = store.files_of(company_id, file.owner_type, file.owner_id)
    order = {role: number for number, role in enumerate(ROLE_ORDER)}
    siblings.sort(
        key=lambda each: (order.get(each.role, len(order)), each.created_at, str(each.id))
    )
    found = []
    for each in siblings:
        transcript = db.session.scalar(
            select(MediaTranscript)
            .where(MediaTranscript.company_id == company_id, MediaTranscript.file_id == each.id)
            .order_by(MediaTranscript.created_at.desc(), MediaTranscript.id.desc())
            .limit(1)
        )
        if transcript is not None:
            found.append((each, transcript))
    return found


def phrases(company_id: uuid.UUID, task_id: uuid.UUID, settings: dict[str, Any]) -> dict[str, Any]:
    """Number the phrases of all the files of the thing, and keep them on their transcripts."""
    try:
        file = store.get_media(company_id, uuid.UUID(str(settings["file_id"])))
    except (KeyError, ValueError) as error:
        raise JobFailed("This step was not told which file to work on.") from error
    pairs = _by_role(company_id, file)
    if not any(each.id == file.id for each, _ in pairs):
        raise JobFailed("The words of this file are not written yet.")
    made = build([(str(each.id), each.role, row.words, row.language) for each, row in pairs])
    with transaction():
        for each, row in pairs:
            row.phrases = [asdict(phrase) for phrase in made[str(each.id)]]
    mine = made[str(file.id)]
    return {
        "phrases": len(mine),
        "repeats": sum("repeat_of" in each.marks for each in mine),
        "private": sum("private" in each.marks for each in mine),
        "unsure": sum("unsure" in each.marks for each in mine),
    }


def phrase_list(transcript: MediaTranscript) -> list[Phrase]:
    """The phrases of a transcript. The private mark is made again from the text each time, so
    that a list made before a pattern was added or mended never lets a number through."""
    found = [Phrase(**each) for each in transcript.phrases or []]
    for each in found:
        if "private" not in each.marks and (kinds := private_kinds(each.text)):
            each.marks = {**each.marks, "private": kinds}
    return found
