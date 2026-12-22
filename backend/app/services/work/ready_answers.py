"""Four questions answered without any model (S10-09): from the records, in fixed words."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.core.errors import NotFoundError
from app.core.insights import get_insight
from app.core.looks import Nudge, Source, urgent_for
from app.core.money import format_money
from app.core.scope import scoped
from app.core.sentences import say
from app.core.task_kinds import private_kinds
from app.engine.packs import enabled_packs
from app.extensions import db
from app.models.company import Company
from app.models.work import Task
from app.services.company.companies import today_in
from app.services.records import ledger, receivables
from app.services.work import approvals

MOST_LINES = 5
QUESTIONS = (
    "what_next",
    "free_money",
    "who_owes",
    "best_sellers",
    "running_out",
    "open_quotes",
    "money_this_month",
)
# What a company is asked when its kind of business gives no list of its own
DEFAULT = QUESTIONS[:4]
# A question that needs a pack is not shown to a company without it
NEEDS = {"best_sellers": "inventory", "running_out": "inventory", "open_quotes": "client_work"}
MONEY = Source("Money", "/money")


@dataclass(frozen=True)
class Ready:
    lines: list[str]
    sources: list[Source]


def questions_of(company: Company) -> tuple[str, ...]:
    """The ready questions of this company: its own list (from its kind of business), else all."""
    own = (company.settings or {}).get("ready_questions")
    if isinstance(own, list):
        packs = enabled_packs(company.id)
        kept = tuple(
            key for key in own if key in QUESTIONS and (key not in NEEDS or NEEDS[key] in packs)
        )
        if kept:
            return kept
    return DEFAULT


def answer(company: Company, key: str, language: str = "en") -> Ready:
    if key not in QUESTIONS:
        raise NotFoundError("There is no such question.", code="question_not_found")
    return _ANSWERS[key](company, language)


def what_next(company: Company, language: str) -> Ready:
    """The one most urgent thing first; then what else there is, at most three in all."""
    found = [
        nudge
        for nudge in (
            _requests(company.id),
            _stuck(company.id),
            *_ranked(company),
        )
        if nudge is not None
    ]
    if not found:
        return Ready([say("nothing_urgent", language)], [])
    shown = found[:3]
    return Ready(
        [say(nudge.sentence, language, **nudge.values) for nudge in shown],
        list(dict.fromkeys(nudge.source for nudge in shown)),
    )


def _requests(company_id: uuid.UUID) -> Nudge | None:
    waiting = approvals.list_approvals(company_id, status="pending")
    if not waiting:
        return None
    count = "1 request is" if len(waiting) == 1 else f"{len(waiting)} requests are"
    values = {"count": count, "what": waiting[-1].summary}
    return Nudge("requests", values, Source("Needs you", "/"))


def _stuck(company_id: uuid.UUID) -> Nudge | None:
    stuck = db.session.scalars(
        scoped(Task, company_id)
        .where(Task.status == "needs_help", Task.type.not_in(private_kinds()))
        .order_by(Task.created_at)
    ).all()
    if not stuck:
        return None
    count = "1 piece of work is" if len(stuck) == 1 else f"{len(stuck)} pieces of work are"
    values = {"count": count, "what": stuck[0].title}
    return Nudge("stuck", values, Source("Needs you", "/"))


def _ranked(company: Company) -> list[Nudge | None]:
    """Goods, then who is late, then enquiries: the ranks say where each belongs."""
    things = [(thing.rank, thing.find(company)) for thing in urgent_for(enabled_packs(company.id))]
    things.append((40, _late(company)))
    return [nudge for _, nudge in sorted(things, key=lambda each: each[0])]


def _late(company: Company) -> Nudge | None:
    late = receivables.late_payments(company)
    people = [*late.to_remind, *late.reminded]
    if not people:
        return None
    worst = max(people, key=lambda person: (person.days_late, person.late_minor))
    values = {
        "count": "1 customer is" if len(people) == 1 else f"{len(people)} customers are",
        "who": worst.name,
        "amount": format_money(worst.late_minor, company.currency),
        "days": worst.days_late,
    }
    return Nudge("late", values, MONEY)


def free_money(company: Company, language: str) -> Ready:
    if not ledger.has_entries(company.id):
        return Ready([say("no_money", language)], [MONEY])
    totals = ledger.totals(company.id)
    free = totals.cash_minor - totals.held_minor - totals.promised_minor

    def money(minor: int) -> str:
        return format_money(minor, company.currency)

    line = say(
        "free",
        language,
        free=money(free),
        cash=money(totals.cash_minor),
        held=money(totals.held_minor),
        promised=money(totals.promised_minor),
    )
    return Ready([line], [MONEY])


def who_owes(company: Company, language: str) -> Ready:
    owed: dict[str, tuple[int, bool]] = {}
    for bill in receivables.open_bills(company):
        minor, late = owed.get(bill.name, (0, False))
        owed[bill.name] = (minor + bill.bill.open_minor, late or bill.is_late)
    if not owed:
        return Ready([say("owes_nobody", language)], [MONEY])
    total = format_money(sum(minor for minor, _ in owed.values()), company.currency)
    lines = [say("owes_total", language, total=total)]
    for name, (minor, late) in sorted(owed.items(), key=lambda each: -each[1][0])[:MOST_LINES]:
        key = "owes_late" if late else "owes_line"
        lines.append(say(key, language, who=name, amount=format_money(minor, company.currency)))
    return Ready(lines, [MONEY])


def best_sellers(company: Company, language: str) -> Ready:
    insight = get_insight("best_sellers")
    if insight is None or "inventory" not in enabled_packs(company.id):
        return Ready([say("no_products", language)], [])
    found = insight.calculate(company, today_in(company))
    source = Source("Stock", "/stock")
    if not found.rows:
        return Ready([found.why_not or say("nothing_urgent", language)], [source])
    lines = [say("best_total", language)]
    lines += [
        say(
            "best_line",
            language,
            name=row.name,
            amount=format_money(row.value, company.currency),
            note=row.note or "",
        )
        for row in found.rows
    ]
    return Ready(lines, [source])


def running_out(company: Company, language: str) -> Ready:
    insight = get_insight("running_out")
    if insight is None or "inventory" not in enabled_packs(company.id):
        return Ready([say("no_goods", language)], [])
    source = Source("Stock", "/stock")
    rows = insight.calculate(company, today_in(company)).rows[:MOST_LINES]
    if not rows:
        return Ready([say("runs_out_none", language)], [source])
    lines = [say("runs_out_total", language)]
    for row in rows:
        key = "runs_out_line" if row.value >= 0 else "runs_out_line_unknown"
        lines.append(say(key, language, name=row.name, left=row.note, days=row.value))
    return Ready(lines, [source])


def open_quotes(company: Company, language: str) -> Ready:
    insight = get_insight("waiting_quotes")
    if insight is None or "client_work" not in enabled_packs(company.id):
        return Ready([say("no_quotes", language)], [])
    source = Source("Clients", "/clients")
    rows = insight.calculate(company, today_in(company)).rows
    if not rows:
        return Ready([say("quotes_none", language)], [source])
    total = format_money(sum(row.value for row in rows), company.currency)
    key = "quotes_one" if len(rows) == 1 else "quotes_total"
    return Ready([say(key, language, count=len(rows), total=total, oldest=rows[0].note)], [source])


def money_this_month(company: Company, language: str) -> Ready:
    found = get_insight("money_in_out").calculate(company, today_in(company))
    if not found.enough or not found.rows:
        return Ready([say("month_not_enough", language)], [MONEY])
    came, went = (row.value for row in found.rows)
    line = say(
        "month_total",
        language,
        came=format_money(came, company.currency),
        went=format_money(went, company.currency),
    )
    return Ready([line], [MONEY])


_ANSWERS = {
    "what_next": what_next,
    "free_money": free_money,
    "who_owes": who_owes,
    "best_sellers": best_sellers,
    "running_out": running_out,
    "open_quotes": open_quotes,
    "money_this_month": money_this_month,
}
