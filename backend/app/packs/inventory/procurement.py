"""The purchase plan: code makes it (restock.py), the Procurement Manager explains it.

The model never sees a supplier's name, only "Supplier A" (decision D27). Code puts the
names back after every number and name in the sentences was checked.
"""

from __future__ import annotations

import re
import uuid
from decimal import Decimal
from string import ascii_uppercase
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field

from app.core.fact_check import FactBook, Facts, spoken_date
from app.core.quantities import plain
from app.core.task_kinds import TaskContext, TaskKind
from app.engine.agent import Brief, answer_from_facts, look_up
from app.engine.steps import record
from app.engine.tools.registry import Tool
from app.packs.inventory.position import ItemPosition
from app.packs.inventory.restock import Buy, Offer, RestockPlan, SupplierOrder, restock_plan
from app.packs.inventory.units import UNITS
from app.services.company.companies import get_company

RESTOCK_PLAN = "inv.restock_plan"
RESTOCK_OPTIONS = "inv_restock_options"
ALIAS = "Supplier"

INSTRUCTIONS = """\
Explain this purchase plan to the CEO, who has to recommend it to the owner. The plan is
already made: do not change it and do not suggest another one.

- headline: one sentence that says what is bought and why now. Give no amount of money.
- orders: for every supplier in the plan, one or two short sentences in "why": why this
  supplier, and what the owner should know, such as a price that went up or a delivery that
  comes too late. Name the item in every sentence that has a number."""

MAX_LENGTHS = {"headline": 250, "why": 400}


class PlanFor(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cover_days: int = Field(ge=1, le=365, description="For how many days the stock must last")
    wanted: dict[uuid.UUID, Annotated[Decimal, Field(ge=0)]] | None = Field(
        default=None, description="Exact quantities the owner asked for instead, by item"
    )


def run_restock_plan(context: TaskContext) -> dict[str, Any]:
    asked = {key: context.input[key] for key in PlanFor.model_fields if key in context.input}
    plan_for = PlanFor.model_validate(asked)
    with record(context, "code", "plan_restock", asked) as step:
        plan = restock_plan(
            get_company(context.company_id),
            cover_days=plan_for.cover_days,
            wanted=plan_for.wanted,
        )
        tables = _tables(plan)
        step.output = tables
    if not plan.orders:
        return tables | _plain_words(plan)

    facts = look_up(context, RESTOCK_OPTIONS, asked)
    words = answer_from_facts(
        context,
        Brief(
            instructions=INSTRUCTIONS,
            output_schema=answer_schema(plan),
            check=lambda answer: find_mistakes(plan, answer),
        ),
        facts,
    )
    return tables | (_with_names(plan, words) if words else _plain_words(plan))


# --- The tables ---------------------------------------------------------------------------


def _tables(plan: RestockPlan) -> dict[str, Any]:
    return {
        "day": plan.day.isoformat(),
        "currency": plan.currency,
        "cover_days": plan.cover_days,
        "total_minor": plan.total_minor,
        "orders": [
            {
                "supplier_id": str(order.supplier_id),
                "supplier_name": order.supplier_name,
                "arrives_on": order.arrives_on.isoformat(),
                "total_minor": order.total_minor,
                "lines": [_line(buy) for buy in order.buys],
            }
            for order in plan.orders
        ],
        "skipped": [
            {"name": skipped.item.name, "reason": skipped.reason} for skipped in plan.skipped
        ],
    }


def _line(buy: Buy) -> dict[str, Any]:
    change = buy.price_change
    return {
        "item_id": str(buy.item.item_id),
        "name": buy.item.name,
        "unit": buy.item.unit,
        "quantity": plain(buy.offer.quantity),
        "price_minor": buy.offer.price_minor,
        "total_minor": buy.offer.total_minor,
        "on_hand": plain(buy.item.on_hand),
        "days_left": buy.item.days_left,
        "arrives_on": buy.arrives_on.isoformat(),
        "late_days": buy.offer.late_days,
        "price_before_minor": change.before_minor if change else None,
        "price_change_percent": change.percent if change else None,
    }


def _with_names(plan: RestockPlan, words: dict[str, Any]) -> dict[str, Any]:
    """The model's sentences with the real names, in the plan's own order."""
    names = {alias: plan.supplier_names[key] for key, alias in aliases(plan).items()}
    found = re.compile("|".join(rf"\b{alias}\b" for alias in names))

    def real(text: str) -> str:
        return found.sub(lambda alias: names[alias[0]], text.strip())

    why = {names[entry["supplier"]]: real(entry["why"]) for entry in words["orders"]}
    tables = _tables(plan)["orders"]
    return {
        "headline": real(words["headline"]),
        "orders": [order | {"why": why[order["supplier_name"]]} for order in tables],
        "words_by": "model",
    }


def _plain_words(plan: RestockPlan) -> dict[str, Any]:
    """Sentences without any model: for a wrong answer, or when nothing is bought."""
    if plan.orders:
        suppliers = len(plan.orders)
        items = len(plan.buys)
        headline = (
            f"{items} {'item' if items == 1 else 'items'} to buy from {suppliers} "
            f"{'supplier' if suppliers == 1 else 'suppliers'}, "
            + (f"enough for {plan.cover_days} days." if plan.cover_days else "as the owner asked.")
        )
    elif plan.skipped:
        headline = "Nothing can be ordered now. See why below."
    else:
        headline = "Nothing has to be ordered today."
    return {
        "headline": headline,
        "orders": [
            order | {"why": _plain_why(plan, plan.orders[index])}
            for index, order in enumerate(_tables(plan)["orders"])
        ],
        "words_by": "code",
    }


CHOSEN = {
    "only": "the only supplier with a price",
    "cheapest": "the cheapest supplier, and it delivers before the stock runs out",
    "cheapest_in_time": "the cheapest supplier that delivers before the stock runs out",
    "fastest": "the fastest supplier, because nobody delivers before the stock runs out",
}


def _chosen_because(buy: Buy) -> str:
    because = CHOSEN[buy.chosen]
    if buy.chosen == "only" and buy.offer.late_days:
        because += ", and it delivers after the stock runs out"
    return because


def _plain_why(plan: RestockPlan, order: SupplierOrder) -> str:
    reasons = dict.fromkeys(_chosen_because(buy) for buy in order.buys)
    sentences = [
        f"{', '.join(buy.item.name for buy in order.buys if _chosen_because(buy) == reason)}: "
        f"{reason}."
        for reason in reasons
    ]
    for buy in order.buys:
        if buy.price_change:
            sentences.append(
                f"{buy.item.name} costs {_change(plan, buy)}."
                if buy.price_change.percent > 0
                else f"{buy.item.name} became cheaper: {_change(plan, buy)}."
            )
    return " ".join(sentences)


def _change(plan: RestockPlan, buy: Buy) -> str:
    change = buy.price_change
    return (
        f"{abs(change.percent)}% {'more' if change.percent > 0 else 'less'} than before "
        f"{spoken_date(change.changed_on)}, when it was {plan.money(change.before_minor)}"
    )


# --- What the model sees ------------------------------------------------------------------


def aliases(plan: RestockPlan) -> dict[uuid.UUID, str]:
    """ "Supplier A" for the largest order, and so on; then those that were only compared."""
    chosen = [order.supplier_id for order in plan.orders]
    compared = {other.supplier_id for buy in plan.buys for other in buy.others} - set(chosen)
    by_name = sorted(compared, key=lambda key: (plan.supplier_names[key], str(key)))
    # With more suppliers than letters, the last ones are left out of the comparison
    return {
        key: f"{ALIAS} {letter}"
        for key, letter in zip([*chosen, *by_name], ascii_uppercase, strict=False)
    }


def restock_options(company_id: uuid.UUID, plan_for: PlanFor) -> dict[str, Any]:
    plan = restock_plan(
        get_company(company_id), cover_days=plan_for.cover_days, wanted=plan_for.wanted
    )
    letters = aliases(plan)
    how_much = (
        {"stock_must_last_days": plan.cover_days}
        if plan.cover_days
        else {"how_much": "The owner chose these quantities."}
    )
    return how_much | {
        "plan": [
            {
                "supplier": letters[order.supplier_id],
                "items": [_describe(plan, buy, letters) for buy in order.buys],
            }
            for order in plan.orders
            if order.supplier_id in letters
        ],
        "not_bought": [
            {"item": skipped.item.name, "reason": skipped.reason} for skipped in plan.skipped
        ],
    }


def _describe(plan: RestockPlan, buy: Buy, letters: dict[uuid.UUID, str]) -> dict[str, Any]:
    unit = buy.item.unit
    about = {
        "item": buy.item.name,
        "buy": f"{plain(buy.offer.quantity)} {unit}",
        "costs": plan.money(buy.offer.total_minor),
        "left_now": f"{plain(buy.item.on_hand)} {unit}",
        "lasts_days": buy.item.days_left,
        "delivery_takes_days": buy.offer.lead_days,
        "chosen_because": _chosen_because(buy),
    }
    if buy.offer.late_days:
        about["days_without_stock"] = buy.offer.late_days
    if buy.item.on_order:
        about["already_on_order"] = f"{plain(buy.item.on_order.quantity)} {unit}"
    if buy.price_change:
        about["price"] = _change(plan, buy)
    about["other_suppliers"] = [
        {
            "supplier": letters[other.supplier_id],
            "costs": plan.money(other.total_minor),
            "delivery_takes_days": other.lead_days,
        }
        for other in buy.others
        if other.supplier_id in letters
    ]
    return about


def answer_schema(plan: RestockPlan) -> dict[str, Any]:
    letters = aliases(plan)
    return {
        "type": "object",
        "properties": {
            "headline": {"type": "string"},
            "orders": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "supplier": {
                            "type": "string",
                            "enum": [letters[order.supplier_id] for order in plan.orders],
                        },
                        "why": {"type": "string"},
                    },
                    "required": ["supplier", "why"],
                },
            },
        },
        "required": ["headline", "orders"],
    }


def find_mistakes(plan: RestockPlan, answer: dict[str, Any]) -> list[str]:
    """Compare every supplier, item, number and date in the answer with the plan."""
    try:
        headline = answer["headline"].strip()
        entries = [(entry["supplier"], entry["why"].strip()) for entry in answer["orders"]]
    except (KeyError, TypeError, AttributeError):
        return ["The answer does not have the asked fields."]

    letters = aliases(plan)
    planned = [letters[order.supplier_id] for order in plan.orders]
    named = [name for name, _ in entries]
    problems = [] if headline else ["headline: it is empty."]
    for name in dict.fromkeys(named):
        if name not in planned:
            problems.append(f"orders: {name!r} is not in the plan.")
        elif named.count(name) > 1:
            problems.append(f"orders: {name} is listed more than once.")
    problems += [f"orders: {name} is missing." for name in planned if name not in named]

    book = _facts(plan)
    problems += book.check("headline", headline, longest=MAX_LENGTHS["headline"])
    for name, why in entries:
        if not why:
            problems.append(f"why: it is empty for {name}.")
        elif name in planned:
            problems += book.check("why", why, longest=MAX_LENGTHS["why"], about=name)
    return problems


def _facts(plan: RestockPlan) -> FactBook:
    letters = aliases(plan)
    book = FactBook(UNITS, alias=ALIAS, names_only=True)
    if plan.cover_days:
        book.general.days.add(Decimal(plan.cover_days))
    book.counts = {Decimal(len(plan.orders)), Decimal(len(plan.buys))}
    book.label(plan.total_minor, "total", "together", "altogether", "in all")

    def add_offer(name: str, offer: Offer) -> None:
        if offer.supplier_id in letters:
            for about in (book.about(name), book.about(letters[offer.supplier_id])):
                about.money_minor.add(offer.total_minor)
                about.days.add(Decimal(offer.lead_days))

    for order in plan.orders:
        supplier = book.about(letters[order.supplier_id])
        supplier.money_minor.add(order.total_minor)
        supplier.dates.add(order.arrives_on)
        for buy in order.buys:
            item = book.about(buy.item.name)
            for offer in (buy.offer, *buy.others):
                add_offer(buy.item.name, offer)
            item.money_minor.add(buy.offer.price_minor)
            item.dates.add(buy.arrives_on)
            item.amounts.add((buy.offer.quantity, buy.item.unit))
            _add_stock(item, buy.item)
            if buy.offer.late_days:
                item.days.add(Decimal(buy.offer.late_days))
            if buy.price_change:
                item.percents.add(Decimal(abs(buy.price_change.percent)))
                item.money_minor.add(buy.price_change.before_minor)
                item.dates.add(buy.price_change.changed_on)
    for skipped in plan.skipped:
        _add_stock(book.about(skipped.item.name), skipped.item)
    return book


def _add_stock(facts: Facts, item: ItemPosition) -> None:
    facts.amounts.add((item.on_hand, item.unit))
    facts.days.add(Decimal(item.reorder_days))
    if item.days_left is not None:
        facts.days.add(Decimal(item.days_left))
    if item.on_order:
        facts.amounts.add((item.on_order.quantity, item.unit))
        if item.on_order.expected_on:
            facts.dates.add(item.on_order.expected_on)


RESTOCK_OPTIONS_TOOL = Tool(
    name=RESTOCK_OPTIONS,
    description="What has to be bought, from which supplier, and what the others would take.",
    label="Compared the suppliers",
    allows="See what suppliers ask and how fast they deliver",
    run=restock_options,
    pack="inventory",
    arguments=PlanFor,
)
RESTOCK_PLAN_KIND = TaskKind(
    RESTOCK_PLAN,
    run_restock_plan,
    step_labels={"plan_restock": "Calculated what to buy, and from whom"},
    owner_only=True,
    asks="Please plan what to buy, from whom, and when it arrives.",
)
