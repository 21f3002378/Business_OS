"""A card of writing down in the owner's language, with before and after (S20-03).

The card's own sentence (``Understood.sentence``) stays English: it is what the owner "saw"
when saving, and the check "this changed since you looked" compares it. In Hindi a second text
is made from the same data by code, so numbers and dates are the same as in the English one.
``changes`` say what happens to cash and stock, calculated from the records before saving.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from app.core.writing import Understood
from app.models.company import Company

Words = Callable[[Company, dict[str, Any], str], str | None]
Changes = Callable[[Company, dict[str, Any]], list[dict[str, str]]]

_words: dict[str, Words] = {}
_changes: dict[str, Changes] = {}


def register(kind: str, *, words: Words | None = None, changes: Changes | None = None) -> None:
    if words:
        _words[kind] = words
    if changes:
        _changes[kind] = changes


def words_for(company: Company, found: Understood, language: str) -> str | None:
    """The sentence in the language, or None: English stays as it is. Never for a card that
    cannot be saved yet (it has no sentence)."""
    if language == "en" or not found.sentence or found.kind not in _words:
        return None
    return _words[found.kind](company, found.data, language)


def changes_for(company: Company, found: Understood) -> list[dict[str, str]]:
    """What happens to cash and stock when it is saved: {"what", "name", "before", "after"}."""
    if not found.ready or found.kind not in _changes:
        return []
    return _changes[found.kind](company, found.data)
