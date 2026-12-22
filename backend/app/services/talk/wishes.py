"""Wishes that nobody can do yet, on one list (S30-07).

When an owner asks the CEO for work that no post can do, the words are written down: the owner
sees the list on the Team page, and the control room sees what many owners ask for. Names are
hidden before anything is written. A wish is one short text, nothing more."""

from __future__ import annotations

import uuid
from collections import defaultdict
from typing import Any

from sqlalchemy import select

from app.core.hide import hide_contact_details
from app.core.history import Actor, audit
from app.core.scope import scoped
from app.core.transaction import transaction
from app.core.words import one_spelling
from app.extensions import db
from app.models.company import Company
from app.models.history import AuditEntry
from app.services.records.contacts import without_people

ACTION = "hiring.not_possible"
LONGEST = 80
MOST_SHOWN = 10


def note(company_id: uuid.UUID, wishes: list[str], *, actor: Actor) -> None:
    """Write the wishes down, in the transaction that is open (or a new one)."""
    clean = []
    for wish in wishes:
        text = " ".join(without_people(company_id, hide_contact_details(wish)).split())
        if text and text.casefold() not in {each.casefold() for each in clean}:
            clean.append(text[:LONGEST])
    if not clean:
        return
    with transaction():
        audit(company_id, ACTION, actor=actor, details={"wishes": clean})


def recent(company_id: uuid.UUID, limit: int = MOST_SHOWN) -> list[dict[str, Any]]:
    """The last wishes of this company, newest first, each with its day."""
    rows = db.session.execute(
        scoped(AuditEntry, company_id)
        .where(AuditEntry.action == ACTION)
        .with_only_columns(AuditEntry.details, AuditEntry.created_at)
        .order_by(AuditEntry.created_at.desc())
    )
    found: list[dict[str, Any]] = []
    for details, at in rows:
        for text in details.get("wishes", []):
            found.append({"text": text, "on": at.date().isoformat()})
            if len(found) == limit:
                return found
    return found


def across_companies() -> list[dict[str, Any]]:
    """For the control room: each wish, folded, with in how many companies it was asked, the
    last day, and how many of those companies are samples. No company names."""
    rows = db.session.execute(
        select(AuditEntry.company_id, AuditEntry.details, AuditEntry.created_at, Company.is_sample)
        .join(Company, Company.id == AuditEntry.company_id)
        .where(AuditEntry.action == ACTION)
    )
    seen: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"text": "", "companies": set(), "samples": set(), "last": ""}
    )
    for company_id, details, at, is_sample in rows:
        for text in details.get("wishes", []):
            each = seen[" ".join(one_spelling(text).split())]
            each["text"] = each["text"] or text
            each["companies"].add(company_id)
            if is_sample:
                each["samples"].add(company_id)
            each["last"] = max(each["last"], at.date().isoformat())
    wishes = [
        {
            "text": each["text"],
            "companies": len(each["companies"]),
            "samples": len(each["samples"]),
            "last": each["last"],
        }
        for each in seen.values()
    ]
    return sorted(wishes, key=lambda each: (each["companies"], each["last"]), reverse=True)
