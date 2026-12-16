"""Key numbers for the home screen.

A template names the numbers its kind of business cares about; the core and the packs
register how each one is calculated. Nothing here is stored.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from app.models.company import Company

Unit = Literal["money", "count", "days"]


@dataclass(frozen=True)
class KeyNumberValue:
    """``value`` is None when there is not enough data yet. ``note`` adds one detail."""

    value: int | None
    note: str | None = None
    # The note tells an amount of money, so only the owner may read it (decision D29)
    note_is_money: bool = False
    # What the number is about, when it is about one thing: the material that runs out first
    subject: str | None = None


@dataclass(frozen=True)
class KeyNumber:
    key: str
    label: str
    unit: Unit
    calculate: Callable[[Company], KeyNumberValue]
    # The key of the department whose room shows this number in the office
    department: str | None = None


_key_numbers: dict[str, KeyNumber] = {}


def register_key_numbers(*numbers: KeyNumber) -> None:
    for number in numbers:
        _key_numbers[number.key] = number


def registered_key_numbers() -> list[KeyNumber]:
    """In the order they were registered: the core first, then the packs."""
    return list(_key_numbers.values())


def get_key_number(key: str) -> KeyNumber | None:
    return _key_numbers.get(key)
