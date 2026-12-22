"""What the head of a company says without a model, from a file (S10-04, S10-09).

A language that lacks a sentence gets the English one.
"""

from __future__ import annotations

import json
from functools import lru_cache

from app.engine.catalog.paths import catalog_file

LANGUAGES = ("en", "hi", "hinglish")
_FILE = catalog_file("talk", "sentences.json")


@lru_cache(maxsize=1)
def _all() -> dict:
    return json.loads(_FILE.read_text(encoding="utf-8"))


def say(key: str, language: str = "en", **values: object) -> str:
    text = _all().get(language, {}).get(key) or _all()["en"][key]
    return text.format(**values)


def ready_questions(language: str = "en") -> dict[str, str]:
    return _all().get(language, {}).get("questions") or _all()["en"]["questions"]
