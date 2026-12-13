"""The restock as the CEO leads it: hand out the parts, then make one recommendation.

The action the owner approves is copied from the purchase plan by code. The model writes two
texts next to it and can change neither an amount nor a supplier (decisions D31, D38).
"""

from __future__ import annotations

import re
import uuid
from datetime import date
from decimal import Decimal
from string import ascii_uppercase
from typing import Any

from app.core.fact_check import FactBook, spoken_date
from app.core.money import format_money
from app.core.scope import scoped
from app.core.task_kinds import AskOwner, HandOut, NeedsHelp, TaskContext, TaskKind
from app.extensions import db
from app.models.org import Member
from app.packs.inventory.procurement import ALIAS
from app.packs.inventory.restock import ORDER_SUPPLIES
from app.packs.inventory.units import UNITS
from app.runtime.agent import Brief, answer_from_facts
from app.runtime.steps import record
from app.services.companies import get_company
from app.services.finance import CashCheck
from app.services.playbooks import next_parts
from app.workforce.finance import add_cash, free_minor, hides_missing_money

RESTOCK = "inv.restock"
# Keys of the playbook's steps whose results are read here. "stock" and "money" may be left out
STOCK, SUPPLY, MONEY = "stock", "supply", "money"
# A price that went up by this much is worth a warning
PRICE_JUMP_PERCENT = 10

INSTRUCTIONS = """\
Your colleagues checked the stock, the suppliers and the money. Write one recommendation to
the owner, who will say yes or no to exactly this purchase.

- headline: one sentence: what you recommend to order and the total. If money is missing, say
  so here.
- reasons: two or three short sentences: what runs out first and when, when the deliveries
  arrive, and what is left of the money. Add a warning only if the facts have one.

Name the item or the supplier in every sentence that has a number about it."""

MAX_LENGTHS = {"headline": 250, "reasons": 600}
SCHEMA = {
    "type": "object",
    "properties": {"headline": {"type": "string"}, "reasons": {"type": "string"}},
    "required": ["headline", "reasons"],
}


def run_restock(context: TaskContext) -> dict[str, Any]:
    if context.checkpoint.get("handed_out") != context.round:
        if context.playbook_run_id is None:
            raise NeedsHelp("This has to be started as a restock, not as a task of its own.")
        state = {"round": context.round, "handed_out": context.round}
        raise HandOut(next_parts(context), context.checkpoint | state)

    results = {key: part.result for key, part in context.parts.items()}
    if SUPPLY not in results:
        raise NeedsHelp("Nobody made a purchase plan.")
    plan, money = results[SUPPLY], _money(results.get(MONEY))
    company = get_company(context.company_id)
    with record(context, "code", "read_colleagues") as step:
        warnings = _warnings(plan, money, company.currency)
        step.output = {"parts": sorted(results), "warnings": warnings}
    if not plan["orders"]:
        return {
            "headline": plan["headline"],
            "reasons": "",
            "orders": [],
            "skipped": plan["skipped"],
            "total_minor": 0,
            "currency": company.currency,
            "words_by": "code",
        }

    facts = _Facts(plan, money, company.currency)
    answer = answer_from_facts(
        context,
        Brief(instructions=INSTRUCTIONS, output_schema=SCHEMA, check=facts.find_mistakes),
        facts.describe(warnings),
    )
    words = facts.with_names(answer) if answer else _plain_words(plan, money, company.currency)
    recommendation = words | {
        "orders": plan["orders"],
        "skipped": plan["skipped"],
        "total_minor": plan["total_minor"],
        "currency": company.currency,
    }
    raise AskOwner(
        ORDER_SUPPLIES,
        exact_action(plan),
        summary=words["headline"],
        card=recommendation | {"warnings": warnings, "colleagues": _colleagues(context)},
        result=recommendation,
    )


def exact_action(plan: dict[str, Any]) -> dict[str, Any]:
    """The purchase plan and nothing else, as the arguments of the action."""
    return {
        "orders": [
            {
                "supplier_id": order["supplier_id"],
                "lines": [
                    {key: line[key] for key in ("item_id", "quantity", "price_minor")}
                    for line in order["lines"]
                ],
            }
            for order in plan["orders"]
        ]
    }


def _money(result: dict[str, Any] | None) -> CashCheck | None:
    if result is None:
        return None
    fields = ("cash", "held", "promised", "purchase", "usual_month")
    return CashCheck(**{f"{name}_minor": result[f"{name}_minor"] for name in fields})


def _colleagues(context: TaskContext) -> list[dict[str, Any]]:
    """Who found what, for "Why?" on the card."""
    members: dict[uuid.UUID, Member] = {
        member.id: member for member in db.session.scalars(scoped(Member, context.company_id))
    }
    return [
        {
            "task_id": str(part.task_id),
            "member_id": str(part.member_id),
            "name": members[part.member_id].display_name,
            "title": members[part.member_id].title,
            "says": part.result.get("headline"),
        }
        for part in context.parts.values()
    ]


def _warnings(plan: dict[str, Any], money: CashCheck | None, currency: str) -> list[str]:
    """What the owner must not miss, whatever the model writes."""
    found = []
    if money and money.verdict == "short":
        found.append(
            f"{format_money(-money.left_minor, currency)} is missing. This would use money that "
            "belongs to customers or is promised to suppliers."
        )
    elif money and money.verdict == "tight":
        found.append(
            f"Only {format_money(money.left_minor, currency)} would be left. A usual month costs "
            f"{format_money(money.usual_month_minor, currency)}."
        )
    for line in _lines(plan):
        if line["late_days"]:
            days = "1 day" if line["late_days"] == 1 else f"{line['late_days']} days"
            found.append(f"{line['name']} runs out {days} before it arrives.")
    for line in _lines(plan):
        if (line["price_change_percent"] or 0) >= PRICE_JUMP_PERCENT:
            before = format_money(line["price_before_minor"], currency)
            now = format_money(line["price_minor"], currency)
            found.append(
                f"{line['name']} costs {line['price_change_percent']}% more than before: "
                f"{now} instead of {before}."
            )
    found += [f"{item['name']} is not bought. {item['reason']}" for item in plan["skipped"]]
    return found


def _lines(plan: dict[str, Any]) -> list[dict[str, Any]]:
    return [line for order in plan["orders"] for line in order["lines"]]


def _plain_words(plan: dict[str, Any], money: CashCheck | None, currency: str) -> dict[str, Any]:
    total = format_money(plan["total_minor"], currency)
    lines = _lines(plan)
    items = "1 item" if len(lines) == 1 else f"{len(lines)} items"
    headline = f"I recommend ordering {items} for {total}."
    if money and money.verdict == "short":
        missing = format_money(-money.left_minor, currency)
        headline = f"{items} should be ordered for {total}, but {missing} is missing."
    first = min(lines, key=lambda line: line["days_left"] or 0)
    days = first["days_left"] or 0
    last = max(date.fromisoformat(order["arrives_on"]) for order in plan["orders"])
    reasons = [
        f"{first['name']} runs out first, in {days} {'day' if days == 1 else 'days'}.",
        f"Everything arrives by {spoken_date(last)}.",
    ]
    if money and money.left_minor >= 0:
        reasons.append(f"{format_money(money.left_minor, currency)} is left afterwards.")
    return {"headline": headline, "reasons": " ".join(reasons), "words_by": "code"}


class _Facts:
    """The colleagues' results as the model may see them, and the check of what it wrote."""

    def __init__(self, plan: dict[str, Any], money: CashCheck | None, currency: str) -> None:
        self.plan, self.money, self.currency = plan, money, currency
        # Decision D27: the names of suppliers stay here
        self.names = {
            f"{ALIAS} {letter}": order["supplier_name"]
            for letter, order in zip(ascii_uppercase, plan["orders"], strict=False)
        }

    def describe(self, warnings: list[str]) -> dict[str, Any]:
        def money(amount_minor: int) -> str:
            return format_money(amount_minor, self.currency)

        facts: dict[str, Any] = {
            "total_of_the_purchase": money(self.plan["total_minor"]),
            "enough_for_days": self.plan["cover_days"],
            "orders": [
                {
                    "supplier": alias,
                    "costs": money(order["total_minor"]),
                    "arrives": spoken_date(date.fromisoformat(order["arrives_on"])),
                    "items": [
                        {
                            "item": line["name"],
                            "buy": f"{line['quantity']} {line['unit']}",
                            "left_now": f"{line['on_hand']} {line['unit']}",
                            "lasts_days": line["days_left"],
                        }
                        for line in order["lines"]
                    ],
                }
                for alias, order in zip(self.names, self.plan["orders"], strict=False)
            ],
            "warnings": [self._without_names(warning) for warning in warnings],
        }
        if self.money:
            about = {
                "free_to_spend_now": money(free_minor(self.money)),
                "a_usual_month_costs": money(self.money.usual_month_minor),
            }
            if self.money.left_minor < 0:
                about["missing"] = money(-self.money.left_minor)
            else:
                about["left_afterwards"] = money(self.money.left_minor)
            facts["money"] = about
        return facts

    def find_mistakes(self, answer: dict[str, Any]) -> list[str]:
        try:
            texts = {key: answer[key].strip() for key in SCHEMA["required"]}
        except (KeyError, TypeError, AttributeError):
            return ["The answer does not have the asked fields."]
        book = self._book()
        problems = [f"{key}: it is empty." for key, text in texts.items() if not text]
        for key, text in texts.items():
            problems += book.check(key, text, longest=MAX_LENGTHS[key])
        if self.money and hides_missing_money(self.money, texts["headline"]):
            problems.append("headline: say that money is missing.")
        return problems

    def _book(self) -> FactBook:
        book = FactBook(UNITS, alias=ALIAS, names_only=True)
        lines = _lines(self.plan)
        book.counts = {Decimal(len(lines)), Decimal(len(self.plan["orders"]))}
        book.general.days.add(Decimal(self.plan["cover_days"]))
        # The total has no supplier of its own, so it needs one of these words
        book.label(self.plan["total_minor"], "total", "cost", "order", "purchase", "for", "buy")
        arrivals = {date.fromisoformat(order["arrives_on"]) for order in self.plan["orders"]}
        # "Everything arrives by 20 December"
        book.general.dates.add(max(arrivals))
        if self.money:
            add_cash(book, self.money)
        for alias, order in zip(self.names, self.plan["orders"], strict=False):
            supplier = book.about(alias)
            supplier.money_minor.add(order["total_minor"])
            supplier.dates.add(date.fromisoformat(order["arrives_on"]))
            for line in order["lines"]:
                item = book.about(line["name"])
                item.dates.add(date.fromisoformat(line["arrives_on"]))
                item.days |= {Decimal(line["days_left"] or 0), Decimal(line["late_days"])}
                item.money_minor |= {line["total_minor"], line["price_minor"]}
                item.amounts |= {
                    (Decimal(line["quantity"]), line["unit"]),
                    (Decimal(line["on_hand"]), line["unit"]),
                }
                if line["price_change_percent"]:
                    item.percents.add(Decimal(abs(line["price_change_percent"])))
                    item.money_minor.add(line["price_before_minor"])
        return book

    def with_names(self, answer: dict[str, Any]) -> dict[str, Any]:
        found = re.compile("|".join(rf"\b{alias}\b" for alias in self.names))
        texts = {
            key: found.sub(lambda alias: self.names[alias[0]], answer[key].strip())
            for key in SCHEMA["required"]
        }
        return texts | {"words_by": "model"}

    def _without_names(self, text: str) -> str:
        for alias, name in self.names.items():
            text = text.replace(name, alias)
        return text


RESTOCK_KIND = TaskKind(
    RESTOCK,
    run_restock,
    step_labels={"read_colleagues": "Read what the colleagues found"},
    owner_only=True,
    plans_again=True,
)
