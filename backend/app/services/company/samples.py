"""A ready-made sample company: its records, its team and its chat, all at once (S29-02).

``demo-fresh`` makes its samples this way, and so does the page "Start from a ready-made
company" when the owner ticks "Sample company". A real company is never filled.
"""

from __future__ import annotations

import json

from app.core.errors import AppError
from app.core.history import Actor
from app.engine.catalog.paths import catalog_file
from app.extensions import db
from app.models.company import Company
from app.scenarios.made_up import fill_company_with_records
from app.services.company import posts
from app.services.talk import chat

# The posts a sample has on top of those of its template, by template
TEAMS = catalog_file("scenarios", "made_up", "demo_teams.json")

# The line of business a sample is made up for, by template
LINES: dict[str, dict[str, str]] = {
    "service_firm": {"key": "projects", "label": "Projects"},
    "software_firm": {"key": "software", "label": "Software"},
    "product_maker": {"key": "makes", "label": "Things we make"},
    "generic_business": {"key": "projects", "label": "Work"},
}


def add_team(company: Company, *, actor: Actor) -> None:
    """The people and AI posts that make a sample look like its kind of business."""
    team = json.loads(TEAMS.read_text(encoding="utf-8")).get(company.template_key)
    if not team:
        return
    for key in team["ai"]:
        posts.add_ai_post(company.id, key, name=None, actor=actor)
    for key, name in team["people"].items():
        posts.mark_person(company.id, key, name=name, actor=actor)
    db.session.commit()


def fill_ready_sample(
    company: Company, *, actor: Actor, line: dict[str, str] | None = None
) -> None:
    """Made-up records, the team of its kind and a week of chat lines, for an empty sample."""
    line = line or LINES.get(company.template_key)
    if line:
        company.settings = company.settings | {
            "business": {"lines": [line], "goods": [], "materials": []}
        }
        db.session.commit()
    add_team(company, actor=actor)
    filled = fill_company_with_records(company.id, actor=actor)
    if filled is not None and filled.problems:
        raise AppError("; ".join(filled.problems), code="sample_not_in_order")
    chat.lines_from_saved_events(company.id)
