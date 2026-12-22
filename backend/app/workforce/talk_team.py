"""The head turns a goal into a team card (sprint 25).

One call of the model chooses posts from the closed list of the company's catalog. Code makes
the card, and only the owner's press adds anybody (D81).
"""

from __future__ import annotations

import uuid
from typing import Any

from app.services.company import team_plan

READ = """\
The owner of this business told you a goal, or asked which employees they need. Choose the posts
that help with exactly that goal, from the list "posts_that_can_be_added".

posts: the keys of at most six posts from the list. Only keys from the list. None when nothing fits.
When the owner asks for "an editor" and does not say of what, choose the post that edits videos if
the list has one.
other_jobs: job titles that the owner named themselves and that are not in the list, as they wrote
them. Usually empty. Never invent a job and never write the name of a person.
cannot: work the owner asks an employee to do that no post in the list could do, in the owner's own
words, copied from the text. Empty when every wish has a post."""


def facts(company_id: uuid.UUID) -> dict[str, str]:
    return {post.key: f"{post.title}: {post.does}" for post in team_plan.open_posts(company_id)}


def schema(keys: list[str]) -> dict[str, Any]:
    item: dict[str, Any] = {"type": "string"}
    if keys:
        item["enum"] = keys
    return {
        "type": "object",
        "properties": {
            "posts": {"type": "array", "items": item},
            "other_jobs": {"type": "array", "items": {"type": "string"}},
            "cannot": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["posts", "other_jobs", "cannot"],
    }
