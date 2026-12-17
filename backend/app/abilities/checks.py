"""Checks that every ability shares: the code that stands between a model's answer and the
records (D174). No industry words here."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from app.core.words import LETTER, list_words, says

_FILE = Path(__file__).resolve().parents[2] / "abilities_data" / "never_say.json"
_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


@lru_cache(maxsize=1)
def _never() -> dict[str, list[str]]:
    return json.loads(_FILE.read_text(encoding="utf-8"))


def words_stand_in(words: str, text: str) -> bool:
    """The words are in the text, one after the other, whatever the case or the spaces."""
    wanted = list_words(words)
    seen = list_words(text)
    if not wanted:
        return False
    size = len(wanted)
    return any(seen[start : start + size] == wanted for start in range(len(seen) - size + 1))


def promises(text: str) -> list[str]:
    """What a question to a client or a line to the owner must never say: a price, a
    discount, a date promise or a commitment. The words that were found, or nothing."""
    found = [word for word in _never()["words"] if says(re.escape(word), text)]
    low = text.casefold()
    money = _never()["money"]
    # A currency sign or word next to a number, or a number that is an amount in words
    for sign in money:
        escaped = re.escape(sign)
        near = rf"(?:{escaped}\s*{_NUMBER.pattern})|(?:{_NUMBER.pattern}\s*{escaped}(?!{LETTER}))"
        if re.search(near, low):
            found.append(sign)
    return sorted(set(found))
