"""Passwords that are too easy to guess (S14-09).

The length is Flask-Security's (10 or more). This adds a list: the word itself, or the word
with digits, symbols or a year around it, is refused, and so is one letter or one digit
repeated, a plain run like 1234567890, and the part of the e-mail before the @.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from app.core.errors import ValidationFailedError

MESSAGE = "That password is too easy to guess. Use a longer one that is not a plain word."
_FILE = Path(__file__).with_name("common_passwords.txt")
_RUNS = ("01234567890", "1234567890123", "abcdefghijklmnopqrstuvwxyz", "qwertyuiopasdfghjklzxcvbnm")


@lru_cache(maxsize=1)
def _words() -> frozenset[str]:
    return frozenset(
        line.strip().casefold() for line in _FILE.read_text("utf-8").splitlines() if line.strip()
    )


def is_too_easy(password: str, email: str = "") -> bool:
    low = password.casefold()
    core = re.sub(r"[^a-z]", "", low)
    if low in _words() or core in _words():
        return True
    if len(set(low)) <= 2:
        return True
    if any(low in run or low in run[::-1] for run in _RUNS):
        return True
    name = email.split("@")[0].casefold()
    return bool(name) and len(name) >= 4 and (name in low or core == re.sub(r"[^a-z]", "", name))


def check(password: str, email: str = "") -> None:
    if is_too_easy(password, email):
        raise ValidationFailedError(MESSAGE, fields=[{"field": "password", "message": MESSAGE}])
