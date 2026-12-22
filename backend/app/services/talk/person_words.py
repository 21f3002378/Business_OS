"""Which department a job title belongs to, by the words of ``person_words.json``.

The file is in the catalog ``company``.

A person on the team always has a department (S30-06): the owner can change it, but nobody
is left outside the chart. Code decides; no model is asked."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from functools import cache

from app.core.words import says
from app.engine.catalog.paths import catalog_file

_FILE = catalog_file("company", "person_words.json")


@cache
def _words() -> dict[str, str]:
    data = json.loads(_FILE.read_text(encoding="utf-8"))
    return {key: "|".join(re.escape(word) for word in words) for key, words in data.items()}


def department_key_for(title: str, allowed: Iterable[str] | None = None) -> str | None:
    """The first department (in the order of the file) whose words are in the title and that
    is among ``allowed``. None when no word matches."""
    keep = None if allowed is None else set(allowed)
    for key, pattern in _words().items():
        if (keep is None or key in keep) and says(pattern, title):
            return key
    return None
