"""The health of each team, and the week's numbers, as numbered facts (S45-03, D272).

Plain code, no model. A team is a department of the company. Readers count signals over a window
of days: the core's own here, the packs' through ``Pack.health`` (the engine never imports a pack).
Code writes every fact from the words in ``catalog/company/management.json``: counts, days, credits
and the names of departments, posts and rules. A fact never names a client or a person, and never
holds an amount of money (D29, D68): money is only a change in percent.

This file is imported by ``app/engine/packs.py``; what it needs of the services it imports inside
the functions.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any

from flask import current_app

FILE = "management.json"
COMPANY = "company"


@dataclass(frozen=True)
class Signal:
    """One count of one team. ``days`` 0: how it stands now, with no number of last week."""

    department_key: str | None
    key: str
    count: int
    of: int | None = None
    unit: str = "count"
    days: int = 7
    # A rule or a setting the signal is about, with its label from data
    target: str | None = None
    label: str | None = None
    # A number that goes with it: the hours of a wait, the days a client took to answer
    value: int | None = None


# (company_id, first day, last day) -> the signals of those days
HealthReader = Callable[[uuid.UUID, date, date], list[Signal]]
_readers: list[tuple[str | None, HealthReader]] = []


def register_health(*readers: HealthReader, pack: str | None = None) -> None:
    """A pack's readers run only for a company that uses the pack."""
    for reader in readers:
        if (pack, reader) not in _readers:
            _readers.append((pack, reader))


def words() -> dict[str, Any]:
    return _words(str(Path(current_app.config["BUILDER_DATA_DIR"]) / FILE))


@lru_cache(maxsize=4)
def _words(path: str) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _said(entry: dict[str, Any], language: str) -> str:
    return entry.get(language) or entry["en"]


# --- Windows and readers ------------------------------------------------------------------


@dataclass(frozen=True)
class Week:
    today: date
    first: date
    last: date
    first_before: date
    last_before: date

    @property
    def monday(self) -> date:
        return self.today - timedelta(days=self.today.weekday())


def week_of(company_id: uuid.UUID) -> Week:
    from app.services.company.companies import get_company, today_in

    today = today_in(get_company(company_id))
    return Week(
        today, today - timedelta(days=6), today, today - timedelta(days=13), today - timedelta(7)
    )


def signals_of(company_id: uuid.UUID, first: date, last: date) -> list[Signal]:
    """Every reader's signals for these days: the core's, then those of the company's packs."""
    from app.engine.packs import enabled_packs

    packs = set(enabled_packs(company_id))
    found = list(core_signals(company_id, first, last))
    for pack, reader in _readers:
        if pack is None or pack in packs:
            found += reader(company_id, first, last)
    return found


def _same(signal: Signal) -> tuple[str | None, str, str | None]:
    return signal.department_key, signal.key, signal.target


def week_signals(company_id: uuid.UUID) -> list[dict[str, Any]]:
    """The signals of the last 7 days, each with its number of the 7 days before."""
    week = week_of(company_id)
    now = signals_of(company_id, week.first, week.last)
    before = {
        _same(each): each.count
        for each in signals_of(company_id, week.first_before, week.last_before)
        if each.days
    }
    return [
        asdict(each) | {"before": before.get(_same(each), 0) if each.days == 7 else None}
        for each in now
    ]


# --- The core's readers -------------------------------------------------------------------


def core_signals(company_id: uuid.UUID, first: date, last: date) -> list[Signal]:
    """Work that needed help, what waits for the owner, credits against the plan and the budget,
    and the signals that point to a missing team or post."""
    from sqlalchemy import func, select

    from app.models.work import Task
    from app.services.company.companies import get_company, today_in
    from app.services.work.use import midnight

    company = get_company(company_id)
    start, end = midnight(company, first), midnight(company, last + timedelta(days=1))
    departments = _member_departments(company_id)
    counts: dict[str | None, int] = {}
    for member_id, count in db_rows(
        select(Task.assignee_id, func.count())
        .where(
            Task.company_id == company_id,
            Task.status == "needs_help",
            Task.assignee_id.is_not(None),
            Task.created_at >= start,
            Task.created_at < end,
        )
        .group_by(Task.assignee_id)
    ):
        key = departments.get(member_id)
        counts[key] = counts.get(key, 0) + count
    found = [Signal(key, "needs_help", count) for key, count in counts.items() if key]
    if last >= today_in(company):
        found += _now_signals(company_id, departments, last)
    return found


def db_rows(query: Any) -> list[Any]:
    from app.extensions import db

    return list(db.session.execute(query).all())


def _member_departments(company_id: uuid.UUID) -> dict[uuid.UUID, str]:
    from sqlalchemy import select

    from app.models.org import Department, Member

    return {
        member_id: key
        for member_id, key in db_rows(
            select(Member.id, Department.key)
            .join(Department, Department.id == Member.department_id)
            .where(Member.company_id == company_id)
        )
    }


def _now_signals(company_id: uuid.UUID, departments: dict, last: date) -> list[Signal]:
    return [
        *_waiting_for_owner(company_id, departments),
        *_credits(company_id, departments),
        *_pointers(company_id, last),
        *_rules(company_id, departments),
    ]


def _waiting_for_owner(company_id: uuid.UUID, departments: dict) -> list[Signal]:
    from sqlalchemy import select
    from sqlalchemy.orm import aliased

    from app.models.control import Approval
    from app.models.work import Task
    from app.services.work.tasks import now_utc

    hours = int(words()["wait_hours"])
    now = now_utc()
    counts: dict[str, int] = {}
    for (member_id,) in db_rows(
        select(Approval.requested_by_id).where(
            Approval.company_id == company_id,
            Approval.status == "pending",
            Approval.created_at < now - timedelta(hours=hours),
        )
    ):
        if key := departments.get(member_id):
            counts[key] = counts.get(key, 0) + 1
    parent = aliased(Task)
    for (member_id,) in db_rows(
        select(parent.assignee_id)
        .join(Task, Task.parent_id == parent.id)
        .where(
            Task.company_id == company_id,
            Task.status == "waiting",
            Task.part_kind == "wait",
            Task.remind_on < now,
        )
    ):
        if key := departments.get(member_id):
            counts[key] = counts.get(key, 0) + 1
    return [Signal(key, "waiting_owner", n, days=0, value=hours) for key, n in counts.items()]


def _credits(company_id: uuid.UUID, departments: dict) -> list[Signal]:
    """Credits of this month of each department's members, against its team's plan; and the
    company's spending against its budget."""
    from sqlalchemy import func, select

    from app.models.credits import CreditEntry
    from app.models.work import Task
    from app.services.company import teams
    from app.services.company.companies import get_company, today_in
    from app.services.work import budgets
    from app.services.work.use import SPENT, midnight

    company = get_company(company_id)
    since = midnight(company, today_in(company).replace(day=1))
    used: dict[str, int] = {}
    for member_id, credits in db_rows(
        select(Task.assignee_id, -func.sum(CreditEntry.credits))
        .join(Task, Task.id == CreditEntry.task_id)
        .where(
            CreditEntry.company_id == company_id,
            CreditEntry.kind.in_(SPENT),
            CreditEntry.created_at >= since,
        )
        .group_by(Task.assignee_id)
    ):
        if (key := departments.get(member_id)) and credits:
            used[key] = used.get(key, 0) + int(credits)
    plans = {doc.department: doc.key for doc in teams.all_teams().values()}
    found = []
    for key, credits in used.items():
        plan = teams.credits_a_month(company_id, plans[key]) if key in plans else None
        found.append(Signal(key, "credits_plan", credits, plan or None, "credits", 0))
    budget = budgets.of(company_id)
    if budget.monthly_credits:
        near = 1 if budget.near else 0
        found.append(
            Signal(
                None,
                "credits_budget",
                budget.spent,
                budget.monthly_credits,
                "credits",
                0,
                value=near,
            )
        )
    return found


def _pointers(company_id: uuid.UUID, last: date) -> list[Signal]:
    """What points to a team or a post the company lacks: its departments, and how many records
    it wrote down lately (D29: a count, never what they say)."""
    from sqlalchemy import func, select

    from app.models.contact import Contact
    from app.models.ledger import LedgerEntry
    from app.models.org import Department
    from app.services.company.companies import get_company
    from app.services.work.use import midnight

    days = int(words()["records_days"])
    company = get_company(company_id)
    since = last - timedelta(days=days - 1)
    there = {
        key for (key,) in db_rows(select(Department.key).where(Department.company_id == company_id))
    }
    found = [
        Signal(key, f"has_department:{key}", 1 if key in there else 0, days=0)
        for key in _rule_departments()
    ]
    ledger = db_rows(
        select(func.count()).where(
            LedgerEntry.company_id == company_id, LedgerEntry.entry_date >= since
        )
    )[0][0]
    contacts = db_rows(
        select(func.count()).where(
            Contact.company_id == company_id, Contact.created_at >= midnight(company, since)
        )
    )[0][0]
    found.append(Signal(None, "records_90d", int(ledger + contacts), days=0, value=days))
    return found


def _rule_departments() -> list[str]:
    """The departments of the teams that a rule of the weekly look may propose."""
    from app.services.company import teams

    found = []
    for rule in words()["rules"]:
        if rule["kind"] == "add_team":
            key = teams.get_team(rule["team"]).department
            if key not in found:
                found.append(key)
    return found


def _rules(company_id: uuid.UUID, departments: dict) -> list[Signal]:
    """Rules the owner switched off whose event still comes, and schedules whose last runs all
    needed help (for the switch candidates)."""
    from sqlalchemy import func, select

    from app.engine.dispatcher import OFF_BY_OWNER
    from app.models.history import AuditEntry, Event
    from app.models.work import Task, Trigger
    from app.services.work.tasks import now_utc

    rules = {rule["kind"]: rule for rule in words()["rules"]}
    now = now_utc()
    found: list[Signal] = []
    triggers = [
        each
        for (each,) in db_rows(
            select(Trigger).where(Trigger.company_id == company_id, Trigger.key.not_like("%~%"))
        )
    ]
    on_rule = rules.get("switch_on")
    for trigger in triggers:
        member = trigger.target.get("member_id")
        department = departments.get(uuid.UUID(member)) if member else None
        label = trigger.target.get("label") or trigger.key
        if on_rule and trigger.target.get(OFF_BY_OWNER) and trigger.kind == "event":
            switched = db_rows(
                select(func.max(AuditEntry.created_at)).where(
                    AuditEntry.company_id == company_id,
                    AuditEntry.action == "trigger.switched",
                    AuditEntry.target_id == trigger.id,
                )
            )[0][0]
            if switched is None or switched > now - timedelta(weeks=int(on_rule["off_weeks"])):
                continue
            days = int(on_rule["days"])
            came = db_rows(
                select(func.count()).where(
                    Event.company_id == company_id,
                    Event.type == trigger.event_type,
                    Event.occurred_at >= now - timedelta(days=days),
                )
            )[0][0]
            found.append(
                Signal(
                    department,
                    "switched_off",
                    int(came),
                    None,
                    "count",
                    0,
                    trigger.key,
                    label,
                    days,
                )
            )
        off_rule = rules.get("switch_off")
        if off_rule and trigger.kind == "schedule" and trigger.enabled:
            last = [
                status
                for (status,) in db_rows(
                    select(Task.status)
                    .where(
                        Task.company_id == company_id,
                        Task.idempotency_key.like(f"trigger:{trigger.key}:%"),
                    )
                    .order_by(Task.created_at.desc())
                    .limit(int(off_rule["tasks"]))
                )
            ]
            if len(last) == int(off_rule["tasks"]) and all(each == "needs_help" for each in last):
                found.append(
                    Signal(
                        department, "help_streak", len(last), None, "count", 0, trigger.key, label
                    )
                )
    return found


# --- Facts --------------------------------------------------------------------------------


def team_names(company_id: uuid.UUID) -> dict[str, str]:
    """The name of each department as the company calls it, else its fixed name (D60)."""
    from sqlalchemy import select

    from app.models.org import Department
    from app.services.company.building_blocks import building_blocks

    blocks = building_blocks()
    names = {block.key: block.name for block in blocks.departments}
    names[blocks.leadership.key] = blocks.leadership.name
    names.update(
        dict(
            db_rows(
                select(Department.key, Department.name).where(Department.company_id == company_id)
            )
        )
    )
    return names


def _rank(kind: str, entry: dict[str, Any]) -> int:
    """What got worse first, then what needs the owner, then what points to a team, then the
    rest."""
    before = entry.get("before")
    if kind == "bad" and before is not None and entry["count"] > before:
        return 0
    if kind == "owner" or (kind == "owner_when_near" and entry.get("value")):
        return 1
    if kind == "team":
        return 2
    return 3


def _worth_saying(kind: str, entry: dict[str, Any], said: dict[str, Any]) -> bool:
    if said.get("only_when") == "missing":
        return entry["count"] == 0
    if kind in ("bad", "owner"):
        return entry["count"] > 0 or bool(entry.get("before"))
    return entry["count"] > 0 or bool(entry.get("of"))


def health_facts(
    company_id: uuid.UUID, entries: list[dict[str, Any]], language: str = "en"
) -> list[dict[str, Any]]:
    """Each signal worth saying, as a fact in code's words, in order, not numbered yet."""
    data = words()
    names = team_names(company_id)
    facts = []
    for entry in entries:
        name = entry["key"].split(":")[0]
        said = data["signals"].get(name)
        if said is None:
            continue
        kind = said["kind"]
        if not _worth_saying(kind, entry, said):
            continue
        department = entry["department_key"] or said.get("department")
        team_name = names.get(department, "") if department else _said(data["company"], language)
        form = said["without_of"] if "without_of" in said and not entry.get("of") else said
        text = _said(form, language).format(
            team=team_name,
            department=team_name,
            count=entry["count"],
            of=entry.get("of") or 0,
            days=entry.get("value") or entry.get("days") or 7,
            hours=entry.get("value") or data["wait_hours"],
            label=entry.get("label") or "",
            before=entry.get("before") or 0,
        )
        if said.get("with_before") and entry.get("before") is not None:
            text = (
                text.removesuffix(".")
                + _said(data["last_week"], language).format(before=entry["before"])
                + "."
            )
        facts.append(
            {
                "team": department or COMPANY,
                "signal": entry["key"],
                "text": text,
                "count": entry["count"],
                "of": entry.get("of"),
                "before": entry.get("before"),
                "target": entry.get("target"),
                "rank": _rank(kind, entry),
            }
        )
    return facts


def numbered(facts: list[dict[str, Any]], most: int | None = None) -> list[dict[str, Any]]:
    """At most ``most`` facts (12, data), what got worse first, each with its id F1, F2, ..."""
    most = most or int(words()["most_facts"])
    ordered = sorted(facts, key=lambda fact: fact.get("rank", 3))[:most]
    return [{"id": f"F{number}"} | fact for number, fact in enumerate(ordered, 1)]


def facts_of_week(*groups: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The facts of the numbers and of the health together, numbered again as one list."""
    return numbered(
        [{k: v for k, v in fact.items() if k != "id"} for group in groups for fact in group]
    )


def health_of_week(company_id: uuid.UUID, language: str = "en") -> dict[str, Any]:
    """The result of the job ``management.health``."""
    week = week_of(company_id)
    entries = week_signals(company_id)
    facts = numbered(health_facts(company_id, entries, language))
    teams_said = sorted({fact["team"] for fact in facts})
    return {
        "headline": f"{_n(len(facts), 'fact')} about {_n(len(teams_said), 'team')}.",
        "week_of": week.monday.isoformat(),
        "signals": entries,
        "facts": facts,
    }


# --- The week's numbers -------------------------------------------------------------------


def numbers_of_week(company_id: uuid.UUID, language: str = "en") -> dict[str, Any]:
    """The result of the job ``management.numbers``: Tara's weekly charts of the last 7 days, or
    the same fixed analyses run by code when there are none. No model; no amount of money."""
    tables, source = _kept_charts(company_id), "kept"
    if not tables:
        tables, source = _charts_by_code(company_id), "code"
    data = words()["numbers"]
    facts = []
    for dataset, function, rows in tables:
        said = data.get(f"{dataset}.{function}")
        if said is None:
            continue
        fact = _number_fact(said, rows, language)
        if fact:
            facts.append({"team": COMPANY, "signal": f"number:{dataset}.{function}"} | fact)
    facts = numbered(facts)
    return {"headline": f"{_n(len(facts), 'number')} of the week.", "from": source, "facts": facts}


def _kept_charts(company_id: uuid.UUID) -> list[tuple[str, str, list[dict[str, Any]]]]:
    from sqlalchemy import select

    from app.models.analysis import AnalysisResult
    from app.services.work.tasks import now_utc

    rows = db_rows(
        select(AnalysisResult.dataset, AnalysisResult.function, AnalysisResult.table_rows)
        .where(
            AnalysisResult.company_id == company_id,
            AnalysisResult.asked_by == "schedule",
            AnalysisResult.state == "answered",
            AnalysisResult.created_at >= now_utc() - timedelta(days=7),
        )
        .order_by(AnalysisResult.created_at.desc())
    )
    found, seen = [], set()
    for dataset, function, table in rows:
        if dataset and function and (dataset, function) not in seen:
            seen.add((dataset, function))
            found.append((dataset, function, list(table or [])))
    return found


def _charts_by_code(company_id: uuid.UUID) -> list[tuple[str, str, list[dict[str, Any]]]]:
    """The fixed analyses of ``catalog/analysis/weekly.json``, run by code (functions.py)."""
    from app.engine.packs import enabled_packs
    from app.services.records import analysis

    wanted = analysis._weekly_file()
    ordered = [each for key in enabled_packs(company_id) for each in wanted["charts"].get(key, [])]
    ordered += wanted["charts"].get("core", [])
    found = []
    for each in ordered:
        answer = analysis.fixed_answer(
            company_id, each["dataset"], each["function"], each["settings"], each["question"]
        )
        if answer is not None:
            found.append((answer["dataset"], answer["function"], list(answer["table"])))
    return found


def _number_fact(
    said: dict[str, Any], rows: list[dict[str, Any]], language: str
) -> dict[str, Any] | None:
    """A change in percent from the last two full rows, or a total. Never the amounts."""
    if "total" in said:
        values = [each.get("value") for each in rows if isinstance(each.get("value"), int | float)]
        if not values:
            return None
        total = int(round(sum(values)))
        return {"text": _said(said["total"], language).format(total=total), "rank": 3}
    full = [
        each
        for each in rows
        if not each.get("so_far") and isinstance(each.get("value"), int | float)
    ]
    if len(full) < 2:
        return None
    before, now = float(full[-2]["value"]), float(full[-1]["value"])
    if before == 0:
        return None
    percent = int(round(abs(now - before) / before * 100))
    way = "same" if percent == 0 else ("more" if now > before else "less")
    worse = way == said.get("worse_when")
    return {
        "text": _said(said[way], language).format(percent=percent),
        "rank": 0 if worse else 3,
    }


def _n(count: int, word: str) -> str:
    return f"{count} {word}" if count == 1 else f"{count} {word}s"
