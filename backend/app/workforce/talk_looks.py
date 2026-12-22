"""What the head of any company may look at (S10-03). Packs add the looks of their industry.

Every look reads the functions that the pages read, so the numbers are the same. Names of
people go out as letters (``names``), and ``teach`` tells the check what is true.
"""

from __future__ import annotations

from datetime import datetime, time, timedelta
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from app.core.fact_check import FactBook, spoken_date
from app.core.looks import Look, Seen, Source
from app.core.money import format_money
from app.core.money_words import (
    CAME_IN,
    CASH,
    FREE,
    FROM_OWNER,
    HELD,
    LEFT_AFTER,
    LEFT_OVER,
    LIMIT,
    LOSS,
    OWED_TO_YOU,
    REQUESTED,
    WENT_OUT,
    YOU_OWE,
)
from app.core.names import Names
from app.core.periods import Period
from app.core.scope import scoped
from app.core.task_kinds import private_kinds
from app.engine.tools.registry import registered_actions
from app.extensions import db
from app.models.company import Company
from app.models.contact import Contact
from app.models.org import Member
from app.models.work import Task
from app.services.company.companies import today_in
from app.services.records import files, finance, ledger, receivables
from app.services.records.contacts import without_people
from app.services.talk import overview
from app.services.talk.period_report import period_report
from app.services.work import approvals, policies
from app.services.work.live_status import live_status
from app.services.work.task_history import finished_time
from app.workforce.money_report import LABELS

MOST_ROWS = 12
FINISHED_DAYS = 7
REQUESTS = Source("Needs you", "/")
OFFICE = Source("Office", "/office")
MONEY = Source("Money", "/money")
RULES = Source("Rules", "/control/rules")

_STATES = {
    "working": "working",
    "needs_help": "stuck and needs you",
    "waits_for_you": "waiting for your yes",
    "with_colleagues": "waiting for a colleague",
    "waiting": "waiting",
    "comes_next": "has work that comes next",
    "free": "free",
    "paused": "paused",
    "no_job": "has no job yet",
}
_RULES = {
    "ask": "asks you first",
    "report": "does it and tells you",
    "allow": "does it without asking",
    "refuse": "may not do it",
}


def team(company: Company, _: Period | None, names: Names) -> Seen:
    now = live_status(company.id, with_money=True)
    members = {member.id: member for member in db.session.scalars(scoped(Member, company.id))}
    people = []
    for each in now.members:
        member = members[each.member_id]
        row = {"name": member.display_name, "title": member.title, "now": _STATES[each.state]}
        if each.task:
            row["work"] = names.hide(each.task.title)
        if each.last:
            row["finished_last"] = names.hide(each.last.task.title)
        people.append(row)
    humans = [
        {"name": names.of(member.display_name), "title": member.title}
        for member in members.values()
        if member.kind == "human" and member.status != "retired"
    ]
    facts = {"ai_employees": people, "people": humans[:MOST_ROWS]}

    def teach(book: FactBook) -> None:
        busy = sum(1 for row in people if row["now"] != "free")
        book.counts |= {len(people), len(humans), busy, len(people) - busy}

    return Seen(facts, teach, (OFFICE,))


def requests(company: Company, _: Period | None, names: Names) -> Seen:
    waiting = approvals.list_approvals(company.id, status="pending")
    rows = []
    for request in waiting[:MOST_ROWS]:
        row = {"what": names.hide(request.summary)}
        if request.amount_minor is not None:
            row["amount"] = format_money(request.amount_minor, company.currency)
        left = (request.card.get("money") or {}).get("left_minor")
        if left is not None:
            row["cash_left_after_it"] = format_money(left, company.currency)
        rows.append(row)
    facts = {"waiting_for_your_yes": rows, "how_many": len(waiting)}

    def teach(book: FactBook) -> None:
        year = today_in(company).year
        book.counts.add(len(waiting))
        for request, row in zip(waiting, rows, strict=False):
            book.learn(row["what"], year=year, money_next_to=REQUESTED)
            if request.amount_minor is not None:
                book.label(request.amount_minor, *REQUESTED)
            left = (request.card.get("money") or {}).get("left_minor")
            if left is not None:
                book.label(left, *LEFT_AFTER)

    return Seen(facts, teach, (REQUESTS,))


def recent_work(company: Company, _: Period | None, names: Names) -> Seen:
    zone = ZoneInfo(company.timezone)
    since = datetime.combine(today_in(company) - timedelta(days=FINISHED_DAYS), time(), tzinfo=zone)
    at = finished_time()
    found = db.session.execute(
        db.select(Task, at)
        .where(Task.company_id == company.id, Task.status == "done")
        .where(Task.type.not_in(private_kinds()), Task.parent_id.is_(None), at >= since)
        .order_by(at.desc())
        .limit(MOST_ROWS)
    ).all()
    rows = []
    for task, when in found:
        row = {"work": names.hide(task.title), "day": spoken_date(when.astimezone(zone).date())}
        headline = (task.result or {}).get("headline")
        if headline:
            row["result"] = names.hide(headline)
        rows.append(row)

    def teach(book: FactBook) -> None:
        year = today_in(company).year
        book.general.days.add(Decimal(FINISHED_DAYS))
        book.counts.add(len(rows))
        book.general.dates |= {when.astimezone(zone).date() for _, when in found}
        for row in rows:
            # An amount of a finished piece of work counts only when the sentence speaks of it
            words = (*row["work"].lower().split(), "work", "report", "काम", "रिपोर्ट", "kaam")
            book.learn(row.get("result", ""), year=year, money_next_to=words)

    return Seen({"finished_in_the_last_7_days": rows}, teach, (OFFICE,), enough=bool(rows))


def money(company: Company, _: Period | None, names: Names) -> Seen:
    totals = ledger.totals(company.id)
    usual = finance.usual_month(company)
    free = totals.cash_minor - totals.held_minor - totals.promised_minor
    amounts = {
        "cash_in_hand": (totals.cash_minor, CASH),
        "of_it_held_for_customers": (totals.held_minor, HELD),
        "you_have_promised_to_pay": (totals.promised_minor, YOU_OWE),
        "free_to_spend": (free, FREE),
        "customers_owe_you": (totals.owed_to_you_minor, OWED_TO_YOU),
        "usual_costs_of_a_month_without_supplies": (usual, ("usual", "normal", "month", "महीने")),
    }
    # "Nothing" is said as such: a zero is hard to word in any language
    facts = {
        key: format_money(minor, company.currency) if minor else "nothing"
        for key, (minor, _) in amounts.items()
    }
    facts["how_free_is_counted"] = "cash less what is held for customers and what you promised"
    any_records = ledger.has_entries(company.id)

    def teach(book: FactBook) -> None:
        for minor, words in amounts.values():
            book.label(minor, *words)

    return Seen(facts if any_records else {}, teach, (MONEY,), enough=any_records)


def owing(company: Company, _: Period | None, names: Names) -> Seen:
    currency = company.currency
    bills = receivables.open_bills(company)
    late = receivables.late_payments(company)
    days_late = {who.name: who.days_late for who in (*late.to_remind, *late.reminded)}
    late_minor = {who.name: who.late_minor for who in (*late.to_remind, *late.reminded)}
    owed: dict[str, int] = {}
    for bill in bills:
        owed[bill.name] = owed.get(bill.name, 0) + bill.bill.open_minor
    rows = []
    for name, minor in sorted(owed.items(), key=lambda each: -each[1])[:MOST_ROWS]:
        row = {"who": names.of(name), "owes_you": format_money(minor, currency)}
        if name in late_minor:
            row["late"] = format_money(late_minor[name], currency)
            row["days_late"] = days_late[name]
        rows.append(row)
    promised = ledger.open_entries(company.id, "commitment")
    suppliers = {
        contact.id: contact.name
        for contact in db.session.scalars(
            scoped(Contact, company.id).where(Contact.id.in_({e.contact_id for e in promised}))
        )
    }
    to_pay: dict[str, int] = {}
    for entry in promised:
        name = suppliers[entry.contact_id]
        to_pay[name] = to_pay.get(name, 0) + entry.open_minor
    pay_rows = [
        {"to": names.of(name), "you_owe": format_money(minor, currency)}
        for name, minor in sorted(to_pay.items(), key=lambda each: -each[1])[:MOST_ROWS]
    ]
    total, late_total, pay_total = (
        sum(owed.values()),
        sum(late_minor.values()),
        sum(to_pay.values()),
    )
    facts = {
        "owes_you": rows,
        "owed_to_you_in_total": format_money(total, currency),
        "of_that_late": format_money(late_total, currency),
        "how_many_owe_you": len(owed),
        "how_many_are_late": len(late_minor),
        "you_still_have_to_pay": pay_rows,
        "you_owe_in_total": format_money(pay_total, currency),
    }

    def teach(book: FactBook) -> None:
        book.counts |= {len(owed), len(late_minor), len(to_pay), len(bills)}
        book.label(total, *OWED_TO_YOU, "total", "कुल")
        book.label(late_total, "late", "देर", "बाकी", "baki", "baaki")
        book.label(pay_total, *YOU_OWE)
        for name, minor in owed.items():
            about = book.about(names.of(name))
            about.money_minor |= {minor, late_minor.get(name, minor)}
            if name in days_late:
                about.days.add(days_late[name])
        for name, minor in to_pay.items():
            book.about(names.of(name)).money_minor.add(minor)

    return Seen(facts, teach, (MONEY,), enough=ledger.has_entries(company.id))


def numbers(company: Company, _: Period | None, names: Names) -> Seen:
    found = [
        each for each in overview.key_numbers(company, with_money=True) if each.value is not None
    ]
    facts: dict[str, Any] = {}
    for each in found:
        value = format_money(each.value, company.currency) if each.unit == "money" else each.value
        facts[each.label] = value

    def teach(book: FactBook) -> None:
        for each in found:
            if each.unit == "money":
                book.label(each.value, each.label.lower(), *(CASH if "cash" in each.key else ()))
            else:
                book.counts.add(each.value)

    return Seen(facts, teach, (Source("Home", "/"),))


def month(company: Company, period: Period | None, names: Names) -> Seen:
    assert period is not None
    report = period_report(company, period.start, period.end)
    currency = company.currency
    named = {
        "earned": (report.earned_minor, CAME_IN),
        "costs": (report.spent_minor, WENT_OUT),
        **(
            {"left_over": (report.left_over_minor, LEFT_OVER)}
            if report.left_over_minor >= 0
            # Named as what it is, so that it cannot be read as a profit
            else {"loss_as_more_went_out_than_came_in": (-report.left_over_minor, LOSS)}
        ),
        "cash_at_the_start": (report.cash_start_minor, CASH),
        "cash_at_the_end": (report.cash_end_minor, CASH),
        "paid_ahead_by_customers_not_yet_earned": (report.paid_ahead_minor, HELD),
        "put_in_by_the_owner": (report.from_owner_minor, FROM_OWNER),
    }
    facts: dict[str, Any] = {
        "from": spoken_date(report.start),
        "to": spoken_date(report.end),
        **{key: format_money(minor, currency) for key, (minor, _) in named.items()},
        "costs_by_kind": {
            LABELS.get(key, key): format_money(minor, currency)
            for key, minor in list(report.spent.items())[:6]
        },
    }
    enough = report.records_since is not None and report.records_since <= report.end
    if enough and report.records_since > report.start:
        facts["records_only_since"] = spoken_date(report.records_since)

    def teach(book: FactBook) -> None:
        book.general.dates |= {report.start, report.end}
        if period.key == "last_30_days":
            book.general.days.add(Decimal(30))
        if report.records_since:
            book.general.dates.add(report.records_since)
        for minor, words in named.values():
            book.label(minor, *words)
        for key, minor in report.spent.items():
            book.label(minor, LABELS.get(key, key).lower(), *WENT_OUT)

    if period.key == "last_30_days":
        source = MONEY
    else:
        kind = "quarter" if period.key.endswith("quarter") else "month"
        back = 1 if period.key.startswith("last") else 0
        label = f"Report, {spoken_date(report.start)} to {spoken_date(report.end)}"
        source = Source(label, f"/money/report?kind={kind}&back={back}")
    return Seen(facts if enough else {}, teach, (source,), enough=enough)


def rules(company: Company, _: Period | None, names: Names) -> Seen:
    allows = {action.name: action.allows for action in registered_actions()}
    members = {str(member.id): member for member in db.session.scalars(scoped(Member, company.id))}
    rows = []
    limits = []
    for rule in policies.list_rules(company.id):
        if rule.applies_to == "all":
            who = "every employee"
        elif member := members.get(rule.target):
            who = names.of(member.display_name) if member.kind == "human" else member.display_name
        else:
            who = rule.target.replace("_", " ")
        row = {
            "work": allows.get(rule.tool_key, rule.tool_key),
            "who": who,
            "rule": _RULES[rule.rule],
        }
        if rule.limit_amount_minor is not None:
            limits.append(rule.limit_amount_minor)
            row["ask_above"] = format_money(rule.limit_amount_minor, company.currency)
        rows.append(row)

    def teach(book: FactBook) -> None:
        for limit in limits:
            book.label(limit, *LIMIT)

    facts = {"rules": rows, "without_a_rule": "the owner is asked first"}
    return Seen(facts, teach, (RULES,))


def owner_files(company: Company, question: str, names: Names) -> Seen:
    """The best pieces of the files the owner allowed, each with the name of its file."""
    found = files.search(company.id, question)
    rows = [
        {
            "from_the_file": names.hide(without_people(company.id, piece.name)),
            "it_says": names.hide(without_people(company.id, piece.text)),
        }
        for piece in found
    ]

    def teach(book: FactBook) -> None:
        # The numbers are the owner's own text. They are not compared with the records
        year = today_in(company).year
        for row in rows:
            book.learn(row["it_says"], year=year)
            book.learn(row["from_the_file"], year=year)

    sources = tuple(dict.fromkeys(Source(piece.name, "/control/files") for piece in found))
    return Seen({"from_your_files": rows}, teach, sources, enough=bool(rows))


def _no_period(company: Company, period: Period | None, names: Names) -> Seen:
    return Seen({})


CORE_LOOKS = (
    Look(
        "files",
        "Looks in your files",
        "what the owner wrote down in their own files: price lists, shop rules, terms, how-tos",
        _no_period,
        search=owner_files,
        there=lambda company: files.any_to_read(company.id),
    ),
    Look("team", "Looks at who does what", "who is busy, stuck or free; who works here", team),
    Look("requests", "Looks at what waits for you", "what needs the owner's yes", requests),
    Look("recent_work", "Looks at finished work", "what was done lately", recent_work),
    Look("money", "Looks at the money", "cash, what is free to spend, can we afford it", money),
    Look("owing", "Looks at open bills", "who owes money, who is late, whom to pay", owing),
    Look("numbers", "Looks at the key numbers", "how the business is doing in general", numbers),
    Look(
        "month",
        "Adds up a month or a quarter",
        "income, costs or profit of a month, quarter or the last 30 days",
        month,
        periods=True,
    ),
    Look("rules", "Looks at the rules", "what employees may do without asking", rules),
)
