"""The datasets of the core: money and AI work. Plain reads, nothing is written."""

from __future__ import annotations

import json
import uuid
from datetime import date
from functools import cache

import pandas as pd
from sqlalchemy import func, select

from app.core.scope import scoped
from app.engine.catalog.paths import catalog_file
from app.engine.tools.analysis.datasets import MOST_ROWS, Dataset
from app.extensions import db
from app.models.credits import CreditEntry
from app.models.ledger import LedgerEntry
from app.models.org import Member
from app.models.work import Task
from app.models.workforce import EmployeeSpec
from app.services.records.contacts import contact_names


@cache
def words() -> dict:
    return json.loads(catalog_file("analysis", "words.json").read_text(encoding="utf-8"))


def _state_of(status: str) -> str:
    if status == "done":
        return "done"
    if status in ("needs_help", "failed"):
        return status
    if status in ("cancelled",):
        return "other"
    return "waiting"


def read_money(company_id: uuid.UUID, first: date | None, last: date | None) -> pd.DataFrame:
    """Cash that moved: posted income and expense. Promises and debts moved no cash."""
    query = scoped(LedgerEntry, company_id).where(
        LedgerEntry.kind.in_(("income", "expense")), LedgerEntry.status == "posted"
    )
    if first:
        query = query.where(LedgerEntry.entry_date >= first)
    if last:
        query = query.where(LedgerEntry.entry_date <= last)
    rows = db.session.scalars(query.order_by(LedgerEntry.entry_date).limit(MOST_ROWS + 1)).all()
    names = contact_names(company_id, {each.contact_id for each in rows if each.contact_id})
    labels = words()["categories"]
    return pd.DataFrame(
        {
            "day": [each.entry_date for each in rows],
            "direction": ["in" if each.kind == "income" else "out" for each in rows],
            "category": [labels.get(each.category, each.category) for each in rows],
            "customer": [names.get(each.contact_id) if each.contact_id else None for each in rows],
            "amount": [each.amount_minor for each in rows],
        }
    )


def read_ai_work(company_id: uuid.UUID, first: date | None, last: date | None) -> pd.DataFrame:
    """One row a task of an AI post, with the credits it took."""
    query = (
        scoped(Task, company_id)
        .join(Member, Member.id == Task.assignee_id)
        .where(Member.kind == "ai")
    )
    if first:
        query = query.where(func.date(Task.created_at) >= first)
    if last:
        query = query.where(func.date(Task.created_at) <= last)
    tasks = db.session.scalars(query.order_by(Task.created_at).limit(MOST_ROWS + 1)).all()
    members = {
        each.id: each
        for each in db.session.scalars(scoped(Member, company_id).where(Member.kind == "ai"))
    }
    titles = _titles(company_id, members)
    spent: dict[uuid.UUID, int] = {}
    for entry in db.session.scalars(
        select(CreditEntry).where(
            CreditEntry.company_id == company_id,
            CreditEntry.task_id.in_([each.id for each in tasks]),
            CreditEntry.kind.in_(("booked", "given_back")),
        )
    ):
        spent[entry.task_id] = spent.get(entry.task_id, 0) + entry.credits
    return pd.DataFrame(
        {
            "day": [each.created_at.date() for each in tasks],
            "post": [
                f"{members[each.assignee_id].display_name} ({members[each.assignee_id].title})"
                for each in tasks
            ],
            "work": [titles.get((each.assignee_id, each.type), each.type) for each in tasks],
            "state": [words()["states"][_state_of(each.status)] for each in tasks],
            # Work takes credits away (a negative entry); the owner reads a plain number
            "credits": [-(spent.get(each.id) or 0) for each in tasks],
        }
    )


def _titles(company_id: uuid.UUID, members: dict) -> dict[tuple[uuid.UUID, str], str]:
    """What the owner reads for each kind of work of each post (from its job description)."""
    specs = {
        each.id: each.spec
        for each in db.session.scalars(
            scoped(EmployeeSpec, company_id).where(
                EmployeeSpec.id.in_(
                    [m.current_spec_id for m in members.values() if m.current_spec_id]
                )
            )
        )
    }
    found = {}
    for member in members.values():
        for kind in (specs.get(member.current_spec_id) or {}).get("task_types", []):
            found[(member.id, kind["key"])] = kind["title"]
    return found


CORE = (Dataset("money", None, read_money), Dataset("ai_work", None, read_ai_work))
