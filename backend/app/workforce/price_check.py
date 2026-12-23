"""The price check (S44-13): once a month, for each active service of the price list, what its
jobs earned an hour against the company's own average, and code's verdict.

Code reads the ``jobs`` dataset, works out every number and gives the verdict: not enough work
to judge, keep the price, or raise it (at most a fixed share more, rounded). Tara only says the
reason in one or two sentences, from code-made fact lines, checked like every analysis answer
(``analyse.explain``, D31); a reason that fails the check is code's plain one.

Nothing here changes a price. Only the owner's press on the card does, through the price list's
own route (D81). The rules and the words are in ``catalog/analysis/price_check.json``.
"""

from __future__ import annotations

import json
import uuid
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal
from functools import cache
from typing import Any

from app.core.scope import scoped
from app.core.task_kinds import TaskContext, TaskKind
from app.engine.abilities.analyse import AnalyseSettings, explain, plain_sentences
from app.engine.catalog.paths import catalog_file
from app.engine.steps import record
from app.engine.tools.analysis import functions as fx
from app.engine.tools.analysis.datasets import docs, info_of, read_dataset
from app.extensions import db
from app.services.company.companies import get_company, today_in

PRICE_CHECK = "an.price_check"
DATASET = "jobs"
FUNCTION = "earnings_an_hour"
RAISE, KEEP, NOT_ENOUGH = "raise", "keep", "not_enough"


@cache
def rules() -> dict[str, Any]:
    return json.loads(catalog_file("analysis", "price_check.json").read_text(encoding="utf-8"))


def words(language: str) -> dict[str, Any]:
    found = rules()["words"]
    return found.get(language) or found["en"]


def _number(value: Any) -> float | None:
    """A float, or None for an empty cell (None, NaN or pandas' own empty)."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return None if number != number else number


def _one(value: float) -> str:
    """One decimal, none when it is whole: 2, 2.5."""
    rounded = round(value, 1)
    return f"{int(rounded):,}" if rounded == int(rounded) else f"{rounded:,.1f}"


def _key(name: Any) -> str:
    return str(name).strip().casefold()


def proposed_price(price: int, an_hour: int, average: int) -> int | None:
    """The price that would bring the service to the average an hour, at most the most rise
    more, rounded to the step (never above the cap). None when the rounded rise is nothing."""
    found = rules()
    step = int(found["round_to_minor"])
    wanted = Decimal(price) * Decimal(average) / Decimal(an_hour)
    cap = Decimal(price) * (1 + Decimal(str(found["most_rise_share"])))
    rounded = int((min(wanted, cap) / step).to_integral_value(ROUND_HALF_UP)) * step
    if rounded > cap:
        rounded -= step
    return rounded if rounded > price else None


def verdict_of(jobs: int, an_hour: int | None, average: int | None) -> str:
    found = rules()
    if jobs < int(found["least_jobs"]) or an_hour is None or not average:
        return NOT_ENOUGH
    if Decimal(an_hour) < Decimal(str(found["low_share"])) * Decimal(average):
        return RAISE
    return KEEP


def _active_items(company_id: uuid.UUID) -> dict[str, Any]:
    from app.packs.client_work.models import PriceItem

    items = db.session.scalars(
        scoped(PriceItem, company_id).where(PriceItem.status == "active").order_by(PriceItem.name)
    )
    return {_key(each.name): each for each in items}


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _average(rows: list[dict[str, Any]]) -> int | None:
    """The company's own earnings an hour over every job with hours."""
    amount = hours = 0.0
    for row in rows:
        spent = _number(row.get("hours"))
        if spent and spent > 0 and row.get("service") is not None:
            amount += _number(row.get("amount")) or 0.0
            hours += spent
    return int(round(amount / hours)) if hours else None


def _card(
    item: Any,
    rows: list[dict[str, Any]],
    an_hour: int | None,
    average: int | None,
    earn_line: fx.FactLine | None,
    ctx: fx.Context,
    period_words: str,
) -> tuple[dict[str, Any], list[fx.FactLine]]:
    """One service: its numbers, code's verdict, and the fact lines of its reason."""
    w, found = words(ctx.language), rules()
    service = item.name
    jobs = len(rows)
    amount = sum(_number(row.get("amount")) or 0.0 for row in rows)
    quantity = sum(_number(row.get("quantity")) or 0.0 for row in rows)
    rounds = _mean([n for row in rows if (n := _number(row.get("rounds"))) is not None])
    days = _mean([n for row in rows if (n := _number(row.get("days"))) is not None])
    hours = sum(n for row in rows if (n := _number(row.get("hours"))) and n > 0)
    verdict = verdict_of(jobs, an_hour, average)
    proposed = None
    if verdict == RAISE:
        proposed = proposed_price(item.price_minor, an_hour, average)
        # A price too small for the step: no rise after rounding
        verdict = RAISE if proposed else KEEP

    def money(value: float | None) -> str:
        return fx.fmt(ctx, value, "money")

    price = money(item.price_minor)
    facts: list[fx.FactLine] = []
    if verdict == NOT_ENOUGH:
        if jobs < int(found["least_jobs"]):
            text = w["verdict_few"].format(
                service=service, jobs=jobs, period=period_words, least=found["least_jobs"]
            )
        else:
            text = w["verdict_no_hours"].format(service=service)
        facts.append(fx.FactLine(text, service))
    elif verdict == RAISE:
        facts.append(
            fx.FactLine(
                w["verdict_raise"].format(
                    service=service,
                    per_hour=money(an_hour),
                    share=fx.percent_text(float(found["low_share"]) * 100),
                    average=money(average),
                ),
                service,
            )
        )
        facts.append(
            fx.FactLine(
                w["proposal_raise"].format(
                    proposed=money(proposed),
                    price=price,
                    rise=fx.percent_text(float(found["most_rise_share"]) * 100),
                ),
                service,
            )
        )
    else:
        facts.append(
            fx.FactLine(
                w["verdict_keep"].format(
                    service=service, per_hour=money(an_hour), average=money(average), price=price
                ),
                service,
            )
        )
    if an_hour is not None:
        facts.append(
            earn_line
            or fx.FactLine(
                fx.words(ctx.language)["earn_line"].format(
                    name=service, per_hour=money(an_hour), hours=_one(hours)
                ),
                service,
            )
        )
    if average:
        facts.append(
            fx.FactLine(fx.words(ctx.language)["earn_average"].format(per_hour=money(average)))
        )
    average_price = int(round(amount / quantity)) if quantity else None
    facts.append(
        fx.FactLine(
            w["jobs_line"].format(
                service=service, jobs=jobs, period=period_words, price=money(average_price)
            ),
            service,
        )
    )
    if rounds is not None:
        facts.append(
            fx.FactLine(w["rounds_line"].format(service=service, rounds=_one(rounds)), service)
        )
    if days is not None:
        facts.append(fx.FactLine(w["days_line"].format(service=service, days=_one(days)), service))
    card = {
        "price_item_id": str(item.id),
        "service": service,
        "unit": item.unit,
        "price_minor": item.price_minor,
        "jobs": jobs,
        "average_price_minor": average_price,
        "rounds": round(rounds, 1) if rounds is not None else None,
        "days": round(days, 1) if days is not None else None,
        "hours": round(hours, 1) if hours else None,
        "an_hour_minor": an_hour,
        "verdict": verdict,
        "proposed_minor": proposed,
        "sentences": [],
        "plain": True,
    }
    return card, facts


def _kept_values(
    card: dict[str, Any], facts: list[fx.FactLine], average: int | None, language: str
) -> dict[str, Any]:
    """The card as an answer row, so later months can be set against this one."""
    tiles = words(language)["tiles"]
    chart: dict[str, Any] = {
        "type": "table",
        "title": "",
        "labels": [],
        "series": [],
        "unit": "money",
    }
    if card["an_hour_minor"] is not None and average:
        chart = {
            "type": "bar",
            "title": tiles["an_hour"],
            "labels": [card["service"], tiles["average"]],
            "series": [
                {
                    "label": tiles["an_hour"],
                    "values": [card["an_hour_minor"], average],
                    "kind": "actual",
                    "guess": [False, False],
                }
            ],
            "unit": "money",
        }
    keys = (
        ("service", "text"),
        ("jobs", "number"),
        ("average_price_minor", "money"),
        ("rounds", "number"),
        ("days", "number"),
        ("hours", "hours"),
        ("an_hour_minor", "money"),
        ("verdict", "text"),
        ("proposed_minor", "money"),
    )
    labels = {
        "service": "Service",
        "average_price_minor": tiles["average_price"],
        "an_hour_minor": tiles["an_hour"],
        "verdict": "Verdict",
        "proposed_minor": "Proposed price",
    }
    return {
        "dataset": DATASET,
        "function": FUNCTION,
        "settings": {
            "by": "service",
            "period": rules()["period"],
            "only": {"service": card["service"]},
        },
        "state": "answered",
        "table_rows": [{key: card[key] for key, _ in keys}],
        "table_columns": [
            {"key": key, "label": labels.get(key) or tiles.get(key, key), "kind": kind}
            for key, kind in keys
        ],
        "chart": chart,
        "facts": [{"text": line.text, "about": line.about} for line in facts],
        "sentences": card["sentences"],
        "plain": card["plain"],
        "language": language,
    }


def run_price_check(context: TaskContext) -> dict[str, Any]:
    found = rules()
    language = str(context.input.get("language") or "en")
    w = words(language)
    period = found["period"]
    period_words = fx.words(language)["periods"][period]
    company = get_company(context.company_id)
    today = today_in(company)
    result: dict[str, Any] = {
        "period": period,
        "average_an_hour_minor": None,
        "cards": [],
        "note": "",
    }
    with record(context, "code", "read_jobs") as step:
        if info_of(context.company_id, DATASET) is None:
            step.output = {"jobs": 0, "services": 0}
            return result | {"note": w["no_pack"]}
        first, last = fx.period_range(period, today)
        frame = read_dataset(context.company_id, DATASET, first, last)
        rows = frame.to_dict("records")
        items = _active_items(context.company_id)
        mine: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in rows:
            if row.get("service") is not None and _key(row["service"]) in items:
                mine[_key(row["service"])].append(row)
        step.output = {"jobs": len(rows), "services": len(mine)}
    if not mine:
        return result | {"note": w["no_jobs"].format(period=period_words)}

    with record(context, "code", "verdicts") as step:
        doc = docs()[DATASET]
        earned = fx.run(
            FUNCTION,
            frame,
            doc,
            {"by": "service", "period": period},
            today=today,
            language=language,
            currency=company.currency,
        )
        per_hour = {_key(row["name"]): int(row["per_hour"]) for row in earned.table}
        earn_lines = {_key(line.about): line for line in earned.facts if line.about}
        average = _average(rows)
        ctx = fx.Context(frame, doc, {}, today, language, company.currency)
        made = [
            _card(
                items[key],
                service_rows,
                per_hour.get(key),
                average,
                earn_lines.get(key),
                ctx,
                period_words,
            )
            for key, service_rows in mine.items()
        ]
        # The busiest services first: they get Tara's reason when there are many
        made.sort(key=lambda each: (-each[0]["jobs"], each[0]["service"].casefold()))
        step.output = {
            "average_an_hour_minor": average,
            "verdicts": {card["service"]: card["verdict"] for card, _ in made},
        }

    most = int(found["most_reasons"])
    settings = AnalyseSettings(**found["reason"])
    # Tara's reason for the busiest ones (each call records its own step), code's for the rest
    for index, (card, facts) in enumerate(made):
        if index < most:
            question = w["question"].format(service=card["service"])
            sentences, plain, _ = explain(
                context, question, facts, language, settings, year=today.year
            )
        else:
            sentences, plain = plain_sentences(facts, settings, language), True
        card["sentences"], card["plain"] = sentences, plain

    with record(context, "code", "keep_cards") as step:
        from app.services.records import analysis

        for card, facts in made:
            analysis.keep_scheduled(
                context,
                _kept_values(card, facts, average, language),
                question=w["question"].format(service=card["service"]),
                details={"state": "answered", "function": FUNCTION, "price_check": True},
            )
        step.output = {"kept": len(made)}

    notes = [earned.note] if earned.note else []
    if len(made) > most:
        notes.append(w["most_reasons"].format(most=most))
    return result | {
        "average_an_hour_minor": average,
        "cards": [card for card, _ in made],
        "note": " ".join(notes),
    }


PRICE_CHECK_KIND = TaskKind(
    PRICE_CHECK,
    run_price_check,
    step_labels={
        "read_jobs": "Read the jobs of the period",
        "verdicts": "Worked out the earnings an hour of each service",
        "keep_cards": "Kept the cards of the price check",
    },
    owner_only=True,
)
