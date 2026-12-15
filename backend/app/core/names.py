"""One letter for every person and business, so that a model never reads who they are
(decisions D27 and D68). Code puts the real names back into the answer.

One ``Names`` belongs to one message: the same somebody has the same letter in the
question, in the facts and in the answer, and another one next time.
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Iterable
from string import ascii_uppercase

from app.core.hide import hide_contact_details, hide_names
from app.core.money_words import (
    CAME_IN,
    CASH,
    FREE,
    HELD,
    LEFT_OVER,
    OWED_TO_YOU,
    WENT_OUT,
    YOU_OWE,
)
from app.core.scope import scoped
from app.core.spoken_numbers import HINDI_WORDS
from app.extensions import db
from app.models.contact import Contact
from app.models.org import Member

# What stands before the letter, for each kind of contact and for people who work here
WORDS = {"customer": "Customer", "client": "Client", "supplier": "Supplier", "partner": "Partner"}
PERSON = "Person"
ALL_WORDS = (*WORDS.values(), PERSON)

# Also somebody's first name, but in small letters they are meant as the word: "paise diya"
_EVERYDAY = (
    frozenset(
        word
        for words in (CASH, HELD, OWED_TO_YOU, YOU_OWE, FREE, CAME_IN, WENT_OUT, LEFT_OVER)
        for phrase in words
        for word in phrase.split()
    )
    | HINDI_WORDS
    | {"may", "will", "sun", "art", "new", "the"}
)


class Names:
    def __init__(self, company_id: uuid.UUID) -> None:
        # Real name to the word before its letter
        self._kinds: dict[str, str] = {}
        for contact in db.session.scalars(scoped(Contact, company_id)):
            self._kinds[contact.name] = WORDS.get(contact.kind, PERSON)
        people = scoped(Member, company_id).where(Member.kind == "human")
        for member in db.session.scalars(people):
            self._kinds.setdefault(member.display_name, PERSON)
        self._aliases: dict[str, str] = {}
        self._real: dict[str, str] = {}

    def of(self, name: str) -> str:
        """The stand-in for one name."""
        alias = self._aliases.get(name)
        if alias is None:
            word = self._kinds.get(name, PERSON)
            number = sum(1 for each in self._real if each.startswith(f"{word} "))
            alias = f"{word} {_letters(number)}"
            self._aliases[name] = alias
            self._real[alias] = name
        return alias

    def hide(self, text: str) -> str:
        """Also a first name. One that several share stands for nobody in particular."""
        text = hide_contact_details(text)
        for name in sorted(self._kinds, key=len, reverse=True):
            if re.search(_whole(name), text, flags=re.IGNORECASE):
                text = hide_names(text, {name: self.of(name)}, least_words=len(name.split()))
        for first, names in self._first_names():
            name = names[0] if len(names) == 1 else first

            def swap(match: re.Match[str], name: str = name) -> str:
                word = match[0]
                if not word[0].isupper() and word.casefold() in _EVERYDAY:
                    return word
                return self.of(name)

            text = re.sub(_whole(first), swap, text, flags=re.IGNORECASE)
        return text

    def show(self, text: str) -> str:
        """The real names again."""
        for alias in sorted(self._real, key=len, reverse=True):
            text = re.sub(_whole(alias), lambda _, name=self._real[alias]: name, text)
        return text

    def aliases(self) -> Iterable[str]:
        """Those given out so far."""
        return list(self._real)

    def _first_names(self) -> list[tuple[str, list[str]]]:
        firsts: dict[str, list[str]] = {}
        for name in self._kinds:
            words = name.split()
            if len(words) > 1 and len(words[0]) > 2:
                firsts.setdefault(words[0], []).append(name)
        return list(firsts.items())


def _whole(text: str) -> str:
    words = r"\s+".join(map(re.escape, text.split()))
    return rf"(?<!\w){words}(?!\w)"


def _letters(number: int) -> str:
    """A, B, …, Z, AA, AB, …"""
    text = ascii_uppercase[number % 26]
    while number >= 26:
        number = number // 26 - 1
        text = ascii_uppercase[number % 26] + text
    return text
