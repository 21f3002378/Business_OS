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
from app.core.scope import scoped
from app.extensions import db
from app.models.contact import Contact
from app.models.org import Member

# What stands before the letter, for each kind of contact and for people who work here
WORDS = {"customer": "Customer", "client": "Client", "supplier": "Supplier", "partner": "Partner"}
PERSON = "Person"
ALL_WORDS = (*WORDS.values(), PERSON)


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
        """Also a first name that only one of them has, when it is written with a capital."""
        text = hide_contact_details(text)
        for name in sorted(self._kinds, key=len, reverse=True):
            if re.search(_whole(name), text, flags=re.IGNORECASE):
                text = hide_names(text, {name: self.of(name)}, least_words=len(name.split()))
        for first, name in self._first_names():
            if re.search(_whole(first), text):
                alias = self.of(name)
                text = text if alias == first else re.sub(_whole(first), alias, text)
        return text

    def show(self, text: str) -> str:
        """The real names again."""
        for alias in sorted(self._real, key=len, reverse=True):
            text = re.sub(_whole(alias), lambda _, name=self._real[alias]: name, text)
        return text

    def aliases(self) -> Iterable[str]:
        """Those given out so far."""
        return list(self._real)

    def _first_names(self) -> list[tuple[str, str]]:
        firsts: dict[str, list[str]] = {}
        for name in self._kinds:
            words = name.split()
            if len(words) > 1 and len(words[0]) > 2:
                firsts.setdefault(words[0], []).append(name)
        return [(first, names[0]) for first, names in firsts.items() if len(names) == 1]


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
