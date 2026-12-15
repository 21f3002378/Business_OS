"""Where things are in the app, and the steps to do them, from a file (S14-03).

The head of the company only picks the topic. The steps are written here, in three languages,
so they are always right, cost no call, and never promise what the app cannot do. A topic with
``available: false`` is planned and is said to be "not possible yet".
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

_FILE = Path(__file__).resolve().parents[2] / "talk_data" / "guide.json"
NONE = "none"


@lru_cache(maxsize=1)
def _topics() -> dict[str, dict[str, Any]]:
    return {each["key"]: each for each in json.loads(_FILE.read_text(encoding="utf-8"))["topics"]}


def topic_keys() -> list[str]:
    return list(_topics())


def get(key: str) -> dict[str, Any] | None:
    return _topics().get(key)


def steps(topic: dict[str, Any], language: str) -> list[str]:
    """The steps in a language; English for a language that lacks them."""
    found = topic["steps"]
    return list(found.get(language) or found["en"])


def for_the_model() -> str:
    """One line for each topic, so that the model can choose the one a question is about."""
    return "\n".join(f"- {key}: {each['label']}" for key, each in _topics().items())
