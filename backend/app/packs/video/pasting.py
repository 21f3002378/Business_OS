"""Comments pasted from a message (S40-04).

The owner pastes what the client wrote on WhatsApp. Code cuts the message into single comments
and reads the second in each ("2:15", "two minutes fifteen", "45 sec"). Then the Delivery
manager sorts every comment into a kind of change (the model only chooses from the list). The
notes join the same list as the ones from the page, marked "pasted"."""

from __future__ import annotations

import re
import uuid
from typing import Any

from app.core.errors import AppError, ValidationFailedError
from app.core.history import Actor, emit_event
from app.packs.video import reviewing

PASTED = "video.comment_pasted"
MOST_COMMENTS = 12
LONGEST_MESSAGE_WORDS = 400

_UNIT_WORDS = (
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen"
)
_UNITS = {w: n for n, w in enumerate(_UNIT_WORDS.split())}  # noqa: SIM905
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50}
_MINUTE = r"(?:minutes?|mins?|min\.?|m)\b"
_SECOND = r"(?:seconds?|secs?|sec\.?|s)\b"


def number_of(words: str) -> int | None:
    """ "fifteen" -> 15, "twenty five" -> 25, "7" -> 7. Nothing else."""
    parts = words.lower().replace("-", " ").split()
    if len(parts) == 1 and parts[0].isdigit():
        return int(parts[0])
    if len(parts) == 1 and parts[0] in _UNITS:
        return _UNITS[parts[0]]
    if len(parts) == 1 and parts[0] in _TENS:
        return _TENS[parts[0]]
    if len(parts) == 2 and parts[0] in _TENS and 0 < _UNITS.get(parts[1], 0) < 10:
        return _TENS[parts[0]] + _UNITS[parts[1]]
    return None


_NUMBER = (
    r"(?:\d{1,3}|(?:twenty|thirty|forty|fifty)"
    r"(?:[ -](?:one|two|three|four|five|six|seven|eight|nine))?"
    r"|" + "|".join(_UNIT_WORDS.split()) + ")"
)


def read_time(text: str) -> float | None:
    """The second a comment is about, or None. Code reads the usual forms; the rest is left
    for a person."""
    clock = re.search(r"(?<![\d:])(\d{1,2}):(\d{2})(?::(\d{2}))?(?![\d:])", text)
    if clock:
        first, second, third = clock.groups()
        if third is not None:
            return int(first) * 3600 + int(second) * 60 + int(third)
        return int(first) * 60 + int(second)
    spoken = re.search(
        rf"\b({_NUMBER})\s*{_MINUTE}(?:\s*(?:and\s+)?({_NUMBER})(?:\s*{_SECOND})?)?",
        text,
        re.IGNORECASE,
    )
    if spoken:
        minutes, seconds = number_of(spoken.group(1)), number_of(spoken.group(2) or "0")
        if minutes is not None and seconds is not None and seconds < 60:
            return float(minutes * 60 + seconds)
    only = re.search(rf"\b({_NUMBER})\s*{_SECOND}", text, re.IGNORECASE)
    if only:
        value = number_of(only.group(1))
        return float(value) if value is not None else None
    return None


def split_message(text: str) -> list[str]:
    """One comment to a line or to a sentence; bullets and numbers at the front are dropped."""
    pieces: list[str] = []
    for line in text.replace("\r", "\n").split("\n"):
        line = re.sub(r"^\s*(?:[-*•]|\d{1,2}[.)])\s+", "", line).strip()
        if not line:
            continue
        # A sentence ends with . ! ? and a space; a time such as 2:15 or 3.5 stays whole
        for part in re.split(r"(?<=[.!?])\s+(?=[A-Z\u0900-\u097F])", line):
            if len(part.split()) >= 2:
                pieces.append(part.strip())
    return pieces


def paste(
    company_id: uuid.UUID, enquiry_id: uuid.UUID, text: str, *, actor: Actor
) -> list[dict[str, Any]]:
    """Cut the pasted message into comments and hand each to the Delivery manager. Returns what
    was handed over (the words and the second code read)."""
    text = text.strip()
    if not text:
        raise ValidationFailedError("Paste what the client wrote.")
    if len(text.split()) > LONGEST_MESSAGE_WORDS:
        raise ValidationFailedError("This is too long. Paste the part that is about the video.")
    review = reviewing.latest_review(company_id, enquiry_id)
    if review is None:
        raise AppError("Open the review first.", code="no_review", status=409)
    comments = split_message(text)
    if not comments:
        raise ValidationFailedError("There is no comment in this message.")
    if len(comments) > MOST_COMMENTS:
        raise ValidationFailedError(
            f"There are more than {MOST_COMMENTS} comments. Paste fewer at a time."
        )
    handed = []
    from app.core.transaction import transaction

    with transaction():
        for comment in comments:
            at = read_time(comment)
            emit_event(
                company_id,
                PASTED,
                {
                    "review_id": str(review.id),
                    "enquiry_id": str(enquiry_id),
                    "text": comment,
                    "at_second": at,
                },
            )
            handed.append({"text": comment, "at_second": at})
    return handed


def section_at(sections: list[dict[str, Any]], second: float | None) -> int:
    """The section a second falls in; the nearest one when it falls between; the first when no
    second was written."""
    if not sections:
        return 1
    if second is None:
        return int(sections[0]["number"])
    for each in sections:
        if each["start"] is not None and each["start"] <= second <= (each["end"] or each["start"]):
            return int(each["number"])
    near = min(sections, key=lambda each: abs((each["start"] or 0) - second))
    return int(near["number"])
