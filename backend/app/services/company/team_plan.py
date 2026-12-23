"""A team for a goal (sprint 25): a card of posts to tick, and one press that adds them.

The model only chooses keys from the company's catalog and copies job titles the owner named.
Everything on the card is made here by code. Nothing exists before ``apply``.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select

from app.core.errors import ValidationFailedError
from app.core.history import Actor, audit
from app.core.scope import scoped
from app.core.transaction import transaction
from app.extensions import db
from app.models.company import Company
from app.models.history import AuditEntry
from app.models.org import Member
from app.services.company import people, posts
from app.services.company.companies import get_company

MOST = 8
ADDED = "team.planned"


def open_posts(company_id: uuid.UUID) -> list[posts.Post]:
    """The posts nobody holds yet: what a team card can propose. The owner's own posts are his
    to add, never proposed (S47-08)."""
    return [
        post
        for post in posts.catalogue(company_id)
        if not post.holder and not post.must and not post.own
    ]


def card_of(company_id: uuid.UUID, keys: Any, titles: Any) -> dict[str, Any] | None:
    """The card, or None when nothing was chosen. A key that is not in the catalog is dropped."""
    known = {post.key: post for post in open_posts(company_id)}
    rows = []
    for key in dict.fromkeys(k for k in (keys or []) if isinstance(k, str)):
        post = known.get(key)
        if post:
            rows.append(
                {
                    "key": post.key,
                    "title": post.title,
                    "name": post.name,
                    "kind": "person" if post.person_only or not post.offered_as_ai else "ai",
                    "person_only": post.person_only,
                    "does": post.does,
                    "credits_a_month": post.credits_a_month,
                    "starts": post.stops_without,
                }
            )
    named = [{"title": t, "name": "", "skills": []} for t in (titles or []) if isinstance(t, str)]
    have = {row["title"].casefold() for row in rows}
    for row in people.look_many(company_id, named):
        if not row["problems"] and row["title"].casefold() not in have:
            have.add(row["title"].casefold())
            suggested = people.department_for(company_id, row["title"])
            rows.append(
                {
                    "key": None,
                    # Where the words of the title put this person; None: the owner chooses
                    "department": suggested,
                    "needs_department": suggested is None,
                    "title": row["title"],
                    "name": row["name"],
                    "kind": "person",
                    "person_only": True,
                    "does": "",
                    "credits_a_month": 0,
                    "starts": [],
                }
            )
    if not rows:
        return None
    return {"group_id": str(uuid.uuid4()), "rows": rows[:MOST]}


def _department_of(company_id: uuid.UUID, row: dict[str, Any]) -> uuid.UUID:
    """A person always has a department: chosen, or one of the fixed ones that is added now."""
    if row.get("department_id"):
        return row["department_id"]
    if row.get("department_key"):
        company = get_company(company_id)
        posts._ensure_department(company, row["department_key"])
        db.session.flush()
        found = posts._department_id(company_id, row["department_key"])
        if found:
            return found
    raise ValidationFailedError(
        f"Choose a department for {row.get('title') or 'this person'}.",
        fields=[{"field": "department_id", "message": "Choose a department."}],
    )


def apply(
    company_id: uuid.UUID, group_id: uuid.UUID, rows: list[dict[str, Any]], *, actor: Actor
) -> list[Member]:
    """Add all ticked rows, or nothing. The same ``group_id`` twice gives the same members."""
    with transaction():
        # Two presses at once wait here, one after the other
        db.session.scalars(select(Company).where(Company.id == company_id).with_for_update()).one()
        before = db.session.scalars(
            scoped(AuditEntry, company_id).where(
                AuditEntry.action == ADDED,
                AuditEntry.details["group_id"].as_string() == str(group_id),
            )
        ).first()
        if before is not None:
            ids = [uuid.UUID(each) for each in before.details["member_ids"]]
            found = db.session.scalars(scoped(Member, company_id).where(Member.id.in_(ids)))
            return sorted(found, key=lambda each: ids.index(each.id))
        if not rows or len(rows) > MOST:
            raise ValidationFailedError(f"Add one to {MOST} posts at once.")
        members = []
        for row in rows:
            key, name = row.get("key"), (row.get("name") or "").strip()
            if not key:
                department_id = _department_of(company_id, row)
                members.append(
                    people.add_person(
                        company_id,
                        name=name or row.get("title") or "",
                        title=row.get("title") or "",
                        department_id=department_id,
                        reports_to_id=None,
                        skills=[],
                        actor=actor,
                    )
                )
            elif row["kind"] == "ai":
                members.append(posts.add_ai_post(company_id, key, name=name or None, actor=actor))
            else:
                members.append(posts.mark_person(company_id, key, name=name, actor=actor))
        audit(
            company_id,
            ADDED,
            actor=actor,
            details={"group_id": str(group_id), "member_ids": [str(m.id) for m in members]},
        )
    return members
