"""The money report: code adds up the ledger, the employee says what it means.

Money held for customers is always shown apart from the owner's own (decisions D18, D35).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from string import ascii_uppercase
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select

from app.core.employee_spec import EmployeeSpecDoc
from app.core.fact_check import FactBook, spoken_date
from app.core.money import format_money
from app.core.task_kinds import TaskContext, TaskKind
from app.core.tools import Tool
from app.extensions import db
from app.models.company import Company
from app.models.ledger import CUSTOMER_ADVANCE, LedgerEntry
from app.runtime.agent import Brief, answer_from_facts, look_up
from app.runtime.steps import record
from app.services import ledger
from app.services.companies import get_company, today_in
from app.services.ledger import Totals

MONEY_REPORT = "fin.money_report"
MONEY_SUMMARY = "fin_money_summary"

WEEK, MONTH = 7, 30
# Who owes the most; the Money page has all of them
MOST_NAMES = 3
ALIAS = "Customer"
LABELS = {
    "sales": "Sales",
    CUSTOMER_ADVANCE: "Paid ahead by customers",
    "owner_funds": "From the owner",
    "supplies": "Supplies",
    "wages": "Wages",
    "rent": "Rent",
    "utilities": "Electricity, gas and water",
    "marketing": "Marketing",
    "platform_fees": "Marketplace fees",
    "other": "Other",
}
REFUNDED = "Given back to customers"

INSTRUCTIONS = """\
Write a short money report for the owner about the last days. The facts say how many days.

- headline: one sentence: what came in and what went out in these days.
- advice: two or three short sentences: what the largest cost was, what is free to spend, and who
  owes the most. Say it if customers paid ahead, because that money is not the owner's yet.

Say in the same sentence what an amount is, for example "came in", "went out", "free to
spend" or "owed". Write whole sentences, such as "Most of it went out for rent, ₹100"."""

MAX_LENGTHS = {"headline": 250, "advice": 600}
SCHEMA = {
    "type": "object",
    "properties": {"headline": {"type": "string"}, "advice": {"type": "string"}},
    "required": ["headline", "advice"],
}


@dataclass(frozen=True)
class MoneyReport:
    day: date
    days: int
    currency: str
    # Category to amount, the largest first. Advances stand apart from sales
    came_in: dict[str, int]
    went_out: dict[str, int]
    totals: Totals
    owing: tuple[ledger.ContactBalance, ...]

    @property
    def in_minor(self) -> int:
        return sum(self.came_in.values())

    @property
    def out_minor(self) -> int:
        return sum(self.went_out.values())

    @property
    def free_minor(self) -> int:
        return self.totals.cash_minor - self.totals.held_minor - self.totals.promised_minor


def money_report(company: Company, days: int) -> MoneyReport:
    today = today_in(company)
    rows = db.session.execute(
        select(LedgerEntry.kind, LedgerEntry.category, func.sum(LedgerEntry.amount_minor))
        .where(
            LedgerEntry.company_id == company.id,
            LedgerEntry.status == "posted",
            LedgerEntry.kind.in_(("income", "expense")),
            LedgerEntry.entry_date > today - timedelta(days=days),
            LedgerEntry.entry_date <= today,
        )
        .group_by(LedgerEntry.kind, LedgerEntry.category)
        .order_by(func.sum(LedgerEntry.amount_minor).desc(), LedgerEntry.category)
    ).all()
    return MoneyReport(
        day=today,
        days=days,
        currency=company.currency,
        came_in={category: int(minor) for kind, category, minor in rows if kind == "income"},
        went_out={category: int(minor) for kind, category, minor in rows if kind == "expense"},
        totals=ledger.totals(company.id),
        owing=tuple(ledger.customer_balances(company.id, limit=MOST_NAMES)),
    )


def days_covered(spec: EmployeeSpecDoc) -> int:
    """A report that comes once a month is about a month, every other one about a week."""
    monthly = any(
        rule.task_type == MONEY_REPORT and rule.cron.split()[2] != "*" for rule in spec.schedules
    )
    return MONTH if monthly else WEEK


def run_money_report(context: TaskContext) -> dict[str, Any]:
    company = get_company(context.company_id)
    days = days_covered(context.spec)
    with record(context, "code", "add_up_money") as step:
        report = money_report(company, days)
        tables = _tables(report)
        step.output = tables
    if not ledger.has_entries(company.id):
        return tables | {
            "headline": "No money is written down yet, so there is nothing to report.",
            "advice": "",
            "words_by": "code",
        }
    facts = look_up(context, MONEY_SUMMARY, {"days": days})
    answer = answer_from_facts(
        context,
        Brief(
            instructions=INSTRUCTIONS,
            output_schema=SCHEMA,
            check=lambda answer: find_mistakes(report, answer),
        ),
        facts,
    )
    return tables | (_with_names(report, answer) if answer else plain_words(report))


def _aliases(report: MoneyReport) -> dict[str, str]:
    pairs = zip(ascii_uppercase, report.owing, strict=False)
    return {f"{ALIAS} {letter}": who.name for letter, who in pairs}


def _with_names(report: MoneyReport, answer: dict[str, Any]) -> dict[str, Any]:
    texts = {key: answer[key].strip() for key in SCHEMA["required"]}
    for alias, name in _aliases(report).items():
        texts = {key: text.replace(alias, name) for key, text in texts.items()}
    return texts | {"words_by": "model"}


def _tables(report: MoneyReport) -> dict[str, Any]:
    def rows(amounts: dict[str, int], *, out: bool) -> list[dict[str, Any]]:
        return [
            {"key": key, "label": _label(key, out=out), "amount_minor": minor}
            for key, minor in amounts.items()
        ]

    return {
        "day": report.day.isoformat(),
        "since": (report.day - timedelta(days=report.days - 1)).isoformat(),
        "days": report.days,
        "currency": report.currency,
        "came_in": rows(report.came_in, out=False),
        "in_minor": report.in_minor,
        "went_out": rows(report.went_out, out=True),
        "out_minor": report.out_minor,
        "cash_minor": report.totals.cash_minor,
        "held_minor": report.totals.held_minor,
        "promised_minor": report.totals.promised_minor,
        "free_minor": report.free_minor,
        "owed_to_you_minor": report.totals.owed_to_you_minor,
        "owing": [
            {"contact_id": str(w.contact_id), "name": w.name, "owed_minor": w.owed_to_you_minor}
            for w in report.owing
        ],
    }


def _label(category: str, *, out: bool) -> str:
    return REFUNDED if out and category == CUSTOMER_ADVANCE else LABELS.get(category, category)


class Period(BaseModel):
    model_config = ConfigDict(extra="forbid")

    days: int = Field(ge=1, le=31, description="How many days back, with today")


def describe_money(company_id: uuid.UUID, period: Period) -> dict[str, Any]:
    report = money_report(get_company(company_id), period.days)

    def money(amount_minor: int) -> str:
        return format_money(amount_minor, report.currency)

    about: dict[str, Any] = {
        "last_days": report.days,
        "until": spoken_date(report.day),
        "came_in": money(report.in_minor),
        "came_in_from": {_label(k, out=False): money(v) for k, v in report.came_in.items()},
        "went_out": money(report.out_minor),
        "went_out_for": {_label(k, out=True): money(v) for k, v in report.went_out.items()},
        "customers_owe_together": money(report.totals.owed_to_you_minor),
        "who_owes_the_most": [
            {"customer": alias, "owes": money(who.owed_to_you_minor)}
            for alias, who in zip(_aliases(report), report.owing, strict=True)
        ],
    }
    if report.totals.held_minor:
        about["paid_ahead_by_customers_and_not_yours_yet"] = money(report.totals.held_minor)
    if report.free_minor < 0:
        about["missing_for_what_is_promised"] = money(-report.free_minor)
    else:
        about["free_to_spend"] = money(report.free_minor)
    return about


def plain_words(report: MoneyReport) -> dict[str, Any]:
    def money(amount_minor: int) -> str:
        return format_money(amount_minor, report.currency)

    headline = (
        f"In the last {report.days} days {money(report.in_minor)} came in and "
        f"{money(report.out_minor)} went out."
    )
    if report.free_minor < 0:
        advice = [f"{money(-report.free_minor)} is missing for what is promised to others."]
    else:
        advice = [f"{money(report.free_minor)} is free to spend."]
    if report.totals.held_minor:
        advice.append(
            f"{money(report.totals.held_minor)} more belongs to customers who paid ahead."
        )
    if report.owing:
        most = report.owing[0]
        advice.append(f"{most.name} owes the most: {money(most.owed_to_you_minor)}.")
    return {"headline": headline, "advice": " ".join(advice), "words_by": "code"}


def find_mistakes(report: MoneyReport, answer: dict[str, Any]) -> list[str]:
    try:
        texts = {key: answer[key].strip() for key in SCHEMA["required"]}
    except (KeyError, TypeError, AttributeError):
        return ["The answer does not have the asked fields."]
    book = _book(report)
    problems = [f"{key}: it is empty." for key, text in texts.items() if not text]
    for key, text in texts.items():
        problems += book.check(key, text, longest=MAX_LENGTHS[key])
    if report.free_minor < 0 and "missing" not in " ".join(texts.values()).casefold():
        problems.append("advice: say how much money is missing.")
    return problems


def _book(report: MoneyReport) -> FactBook:
    """Every amount with the words that may stand next to it."""
    book = FactBook(alias=ALIAS, names_only=True)
    book.general.days.add(Decimal(report.days))
    book.general.dates |= {report.day, report.day - timedelta(days=report.days - 1)}
    book.label(report.in_minor, "came in", "come in", "coming in", "received", "income")
    book.label(report.out_minor, "went out", "gone out", "going out", "spent", "costs", "paid out")
    for amounts, out in ((report.came_in, False), (report.went_out, True)):
        for category, minor in amounts.items():
            label = _label(category, out=out).casefold()
            book.label(minor, label, *_OTHER_WORDS.get(category, ()))
    if report.free_minor < 0:
        book.label(-report.free_minor, "missing", "short")
    else:
        book.label(report.free_minor, "free", "spend")
    book.label(report.totals.held_minor, "ahead", "held", "advance", "belongs to customers")
    book.label(report.totals.owed_to_you_minor, "owe", "together")
    for alias, who in zip(_aliases(report), report.owing, strict=True):
        book.about(alias).money_minor.add(who.owed_to_you_minor)
    return book


_OTHER_WORDS = {
    "platform_fees": ("fee",),
    "utilities": ("electricity", "gas", "water"),
    "supplies": ("supply", "material"),
    "wages": ("wage",),
    "sales": ("sale", "sold"),
    CUSTOMER_ADVANCE: ("ahead", "advance"),
}

MONEY_SUMMARY_TOOL = Tool(
    name=MONEY_SUMMARY,
    description="What came in, what went out, what is free to spend and who owes money.",
    label="Looked up the money of the last days",
    allows="See what came in, what went out and who owes money",
    run=describe_money,
    arguments=Period,
)
MONEY_REPORT_KIND = TaskKind(
    MONEY_REPORT,
    run_money_report,
    step_labels={"add_up_money": "Added up the money of the last days"},
    owner_only=True,
)
