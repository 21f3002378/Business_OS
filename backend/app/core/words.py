"""Which words does a sentence of the owner have? For checks of what a model read in it."""

from __future__ import annotations

import re

# With one of these, a sentence also speaks of things it does not name
GROUP_WORDS = {"all", "everything", "each", "every", "both", "only", "just", "rest", "other"}


def words_of(text: str) -> set[str]:
    found = {word for word in re.findall(r"[^\W\d_]+", text.casefold()) if len(word) > 2}
    # "Boxes" also means "box"
    return (
        found | {w[:-1] for w in found if w[-1] == "s"} | {w[:-2] for w in found if w[-2:] == "es"}
    )
