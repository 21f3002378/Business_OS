"""What the exams said, kept in ``evals/scores.json`` by ``flask check-post --save``."""

from __future__ import annotations

import json
from typing import Any

from app.config import BACKEND_DIR

SCORES = BACKEND_DIR / "evals" / "scores.json"
BAR = 19
OUT_OF = 20


def needed(tried: int) -> int:
    """19 of 20, and with fewer cases all of them."""
    return tried if tried < OUT_OF else -(-tried * BAR // OUT_OF)


def read_scores() -> dict[str, Any]:
    if not SCORES.exists():
        return {"posts": {}, "abilities": {}}
    return json.loads(SCORES.read_text(encoding="utf-8"))


def save_score(kind: str, name: str, work: str, row: dict[str, Any]) -> None:
    scores = read_scores()
    scores.setdefault(kind, {}).setdefault(name, {})[work] = row
    SCORES.write_text(json.dumps(scores, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
