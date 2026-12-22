"""The numbers of a business, in the order its template names them."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import func, select

from app.core.insights import (
    Insight,
    InsightResult,
    Row,
    get_insight,
    register_insights,
    too_little,
)
from app.engine.packs import enabled_packs, registered_packs
from app.extensions import db
from app.models.company import Company
from app.models.ledger import LedgerEntry
from app.services.company.companies import today_in
from app.services.company.templates import get_template
from app.services.records import receivables

# A month can be compared with the last one only when there is a month of records
ENOUGH_DAYS = 30
MOST_ROWS = 5


@dataclass(frozen=True)
class Found:
    insight: Insight
    result: InsightResult


def insights_of(company: Company) -> list[Found]:
    """Those the template names, without those of packs the company does not use."""
    unused = _unused(company)
    today = today_in(company)
    found = []
    for key in get_template(company.template_key).overview.insights:
        insight = get_insight(key)
        if insight is not None and key not in unused:
            found.append(Found(insight, insight.calculate(company, today)))
    return found


def _unused(company: Company) -> set[str]:
    enabled = enabled_packs(company.id)
    return {
        insight.key
        for pack in registered_packs().values()
        if pack.key not in enabled
        for insight in pack.insights
    }


def late_payers(company: Company, today: date) -> InsightResult:
    late = receivables.late_payments(company)
    people = [*late.to_remind, *late.reminded]
    people.sort(key=lambda person: (-person.late_minor, person.name))
    rows = tuple(
        Row(person.name, person.late_minor, note=f"late by {person.days_late} days")
        for person in people[:MOST_ROWS]
    )
    return InsightResult(rows, why_not=None if rows else "Nobody is late with paying.")


def money_in_out(company: Company, today: date) -> InsightResult:
    """This month until today, beside the same days of last month."""
    first = db.session.scalar(
        select(func.min(LedgerEntry.entry_date)).where(
            LedgerEntry.company_id == company.id, LedgerEntry.status == "posted"
        )
    )
    if first is None or (today - first).days < ENOUGH_DAYS:
        return too_little(f"There are not yet {ENOUGH_DAYS} days of records.", first)
    start = today.replace(day=1)
    last_start = (start - timedelta(days=1)).replace(day=1)
    # The same number of days of last month, or all of it when it is shorter
    last_end = min(last_start + (today - start), start - timedelta(days=1))

    def sums(one: date, other: date) -> dict[str, int]:
        rows = db.session.execute(
            select(LedgerEntry.kind, func.sum(LedgerEntry.amount_minor))
            .where(
                LedgerEntry.company_id == company.id,
                LedgerEntry.status == "posted",
                LedgerEntry.kind.in_(("income", "expense")),
                LedgerEntry.entry_date.between(one, other),
            )
            .group_by(LedgerEntry.kind)
        )
        return {kind: int(total) for kind, total in rows}

    now, before = sums(start, today), sums(last_start, last_end)
    compared = first <= last_start
    return InsightResult(
        tuple(
            Row(name, now.get(kind, 0), before.get(kind, 0) if compared else None)
            for kind, name in (("income", "Came in"), ("expense", "Went out"))
        ),
        since=start,
    )


register_insights(
    Insight("money_in_out", "Money this month", "money", money_in_out),
    Insight("late_payers", "Who is late", "money", late_payers),
)
