"""What a model must not read in the owner's own words (decision D27)."""

from __future__ import annotations

import re
from collections.abc import Mapping

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# Eight digits or more, also in groups: "98765 43210", "+91-98765-43210"
_PHONE = re.compile(r"(?<![\w₹])\+?\d(?:[\s().-]{0,2}\d){7,14}(?!\w)")


def hide_contact_details(text: str) -> str:
    text = _EMAIL.sub("(an email address)", text)
    return _PHONE.sub("(a phone number)", text)


def hide_names(text: str, names: Mapping[str, str], *, least_words: int = 2) -> str:
    """Put the other word in place of each name, also when only its first words are written.

    One word of a longer name may mean something else, like the "Paper" of "Paper House",
    so at least ``least_words`` of them must be there. Names that come first win.
    """
    for name, instead in names.items():
        words = [re.escape(word) for word in name.split()]
        for length in range(len(words), min(len(words), least_words) - 1, -1):
            start = r"\s+".join(words[:length])
            text = re.sub(rf"(?<!\w){start}(?!\w)", instead, text, flags=re.IGNORECASE)
    return text
