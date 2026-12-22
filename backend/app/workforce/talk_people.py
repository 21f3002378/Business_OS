"""The head turns "add a tester and a code reviewer" into a card of people (sprint 14).

One call of the model copies the job titles (and a name or skills, when the owner gave them)
out of the sentence. It never invents a name and never adds an AI employee: these are posts
for people (D59, D119). Nothing is saved here: the card has buttons, and only the owner's press
adds the people (D81).
"""

from __future__ import annotations

import uuid
from typing import Any

from app.services.company import people

READ = """\
The owner of this business asked you to add people to the team. Copy out the jobs they named,
so that a card can be made for them to check. You only copy words. Never invent a name, never add
a job they did not say, never work out anything.

people: one for each job or person they named, at most ten. Each has:
- title: the job as they wrote it, for example "Tester" or "Backend developer".
- name: the name of the person if they gave one, as written, else "".
- skills: words for what the person can do, only if they said so, else an empty list.

When they ask for something else, or name no job, give no people."""


def schema() -> dict[str, Any]:
    text = {"type": "string"}
    person = {
        "type": "object",
        "properties": {"title": text, "name": text, "skills": {"type": "array", "items": text}},
        "required": ["title", "name", "skills"],
    }
    return {
        "type": "object",
        "properties": {"people": {"type": "array", "items": person}},
        "required": ["people"],
    }


def card_of(
    company_id: uuid.UUID, rows: list[dict[str, Any]], *, department_id: uuid.UUID | None = None
) -> dict[str, Any] | None:
    """The card (None when no job could be read). It can be changed on the page before saving."""
    asked = [row for row in rows if isinstance(row, dict) and str(row.get("title") or "").strip()]
    if not asked:
        return None
    looked = people.look_many(company_id, asked)
    return {
        "group_id": str(uuid.uuid4()),
        "department_id": str(department_id) if department_id else None,
        "rows": looked,
        "too_many": len(asked) > people.MOST_AT_ONCE,
        "ready": all(not row["problems"] for row in looked),
    }
