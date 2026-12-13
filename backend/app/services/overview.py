"""The key numbers on the home screen.

The company's template lists them by key. The core calculates the ones every business
can have (registered below); packs register their own.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import func, select

from app.core.key_numbers import (
    KeyNumber,
    KeyNumberValue,
    Unit,
    get_key_number,
    register_key_numbers,
)
from app.core.money import format_money
from app.core.packs import enabled_packs, registered_packs
from app.extensions import db
from app.models.company import Company
from app.models.work import Task
from app.services import ledger
from app.services.tasks import FINISHED
from app.services.templates import get_template


@dataclass(frozen=True)
class KeyNumberResult:
    key: str
    label: str
    unit: Unit
    value: int | None
    note: str | None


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
        ).where(Task.company_id == company.id, Task.status.not_in(FINISHED))
    ).one()
    return KeyNumberValue(total, f"{waiting} waiting for you" if waiting else None)


register_key_numbers(
    KeyNumber("cash_on_hand", "Cash on hand", "money", cash_on_hand),
    KeyNumber("unpaid_invoices", "Unpaid invoices", "count", unpaid_invoices),
    KeyNumber("open_tasks", "Open tasks", "count", open_tasks),
)
