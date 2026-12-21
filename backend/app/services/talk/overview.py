"""The key numbers on the home screen.

The company's template lists them by key. The core calculates the ones every business
can have (registered below); packs register their own.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import func, select

from app.core.key_numbers import (
    KeyNumber,
    KeyNumberValue,
    Unit,
    get_key_number,
    register_key_numbers,
    registered_key_numbers,
)
from app.core.money import format_money
from app.core.scope import scoped
from app.core.task_kinds import private_kinds
from app.engine.packs import enabled_packs, registered_packs
from app.extensions import db
from app.models.company import Company
from app.models.org import Department
from app.models.work import Task
from app.services.company.templates import get_template
from app.services.records import ledger
from app.services.work.tasks import FINISHED


@dataclass(frozen=True)
class KeyNumberResult:
    key: str
    label: str
    unit: Unit
    value: int | None
    note: str | None


RESTOCK = "inv.restock"
STOCK_DAYS = "stock_days_left"


def key_numbers(company: Company, *, with_money: bool) -> list[KeyNumberResult]:
    """In the template's order. Numbers of a pack the company does not use are left out.

    Without money, amounts are left out too: the numbers, and notes about them.
    """
    enabled = enabled_packs(company.id)
    unused = {
        number.key
        for pack in registered_packs().values()
        if pack.key not in enabled
        for number in pack.key_numbers
    }
    results = []
    for key in get_template(company.template_key).overview.key_numbers:
        number = get_key_number(key)
        if number is None or key in unused or (number.unit == "money" and not with_money):
            continue
        found = number.calculate(company)
        note = None if found.note_is_money and not with_money else found.note
        results.append(KeyNumberResult(number.key, number.label, number.unit, found.value, note))
    return results


@dataclass(frozen=True)
class RoomNumber:
    department_id: uuid.UUID
    key: str
    label: str
    unit: Unit
    value: int
    note: str | None


def room_numbers(company: Company, *, with_money: bool) -> list[RoomNumber]:
    """One number for each room that has one to show. It does not depend on the template."""
    enabled = enabled_packs(company.id)
    unused = {
        number.key
        for pack in registered_packs().values()
        if pack.key not in enabled
        for number in pack.key_numbers
    }
    departments = db.session.scalars(
        scoped(Department, company.id).order_by(Department.sort_order)
    ).all()
    found = []
    for department in departments:
        for number in registered_key_numbers():
            if number.department != department.key or number.key in unused:
                continue
            if number.unit == "money" and not with_money:
                continue
            value = number.calculate(company)
            if value.value is None:
                continue
            note = None if value.note_is_money and not with_money else value.note
            found.append(
                RoomNumber(department.id, number.key, number.label, number.unit, value.value, note)
            )
            break
    return found


def cash_on_hand(company: Company) -> KeyNumberValue:
    if not ledger.has_entries(company.id):
        return KeyNumberValue(None)
    totals = ledger.totals(company.id)
    note = None
    if totals.held_minor:
        note = f"{format_money(totals.held_minor, company.currency)} of it is held for customers"
    return KeyNumberValue(totals.cash_minor, note, note_is_money=True)


def unpaid_invoices(company: Company) -> KeyNumberValue:
    count, amount_minor = ledger.open_promises(company.id, "receivable")
    note = f"{format_money(amount_minor, company.currency)} to collect" if count else None
    return KeyNumberValue(count, note, note_is_money=True)


def open_tasks(company: Company) -> KeyNumberValue:
    total, waiting = db.session.execute(
        select(
            func.count(),
            func.count().filter(Task.status.in_(("waiting_approval", "needs_help"))),
        ).where(
            Task.company_id == company.id,
            Task.status.not_in(FINISHED),
            Task.type.not_in(private_kinds()),
        )
    ).one()
    return KeyNumberValue(total, f"{waiting} waiting for you" if waiting else None)


register_key_numbers(
    KeyNumber("cash_on_hand", "Cash on hand", "money", cash_on_hand),
    KeyNumber("unpaid_invoices", "Unpaid invoices", "count", unpaid_invoices, "finance"),
    KeyNumber("open_tasks", "Open tasks", "count", open_tasks, "leadership"),
)


@dataclass(frozen=True)
class RunsOut:
    """A material that is gone today while nobody is restocking it, and whom to ask."""

    material: str
    member_id: uuid.UUID
    type: str


def runs_out(company: Company) -> RunsOut | None:
    """For Home, which must not say "nothing needs you" beside "0 days of stock left"."""
    from app.services.talk import talk
    from app.services.work import asking

    number = get_key_number(STOCK_DAYS)
    owners = {n.key: key for key, pack in registered_packs().items() for n in pack.key_numbers}
    if number is None or owners.get(STOCK_DAYS) not in enabled_packs(company.id):
        return None
    found = number.calculate(company)
    if found.value != 0 or not found.subject:
        return None
    on_it = db.session.scalar(
        scoped(Task, company.id)
        .where(Task.type == RESTOCK, Task.status.not_in(("done", "failed", "cancelled")))
        .limit(1)
    )
    if on_it is not None:
        return None
    for contact in talk.contacts(company.id):
        if any(each.work.key == RESTOCK for each in asking.requests_to(contact)):
            return RunsOut(found.subject, contact.id, RESTOCK)
    return None
