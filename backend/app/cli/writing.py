"""``check-writing``: how well sentences become the right card, with the real model (S11-12).

30 sentences in three ways of writing. A card is right when it has the right kinds of things,
the right amounts, and the right day when the sentence names one. A sentence that is a
question must give no card, and one with something missing must give a card that cannot be
saved yet. Nothing is ever saved by the check, and it says so if something was. It uses a
sample company of its own, which is archived again afterwards.
"""

from __future__ import annotations

import json
from datetime import timedelta
from typing import Any

import click
from flask.cli import with_appcontext
from sqlalchemy import func, select

from app.cli.ai import in_ascii
from app.cli.talk import Answered, _company, _open, _owner_id, ask
from app.cli.trial import only_model
from app.config import BACKEND_DIR
from app.extensions import db
from app.models.company import Company
from app.models.written import WrittenDown
from app.services.company.companies import today_in
from app.services.records import ledger

SENTENCES = BACKEND_DIR / "evals" / "sentences.json"
ENOUGH = 27


def _amount_of(thing: dict[str, Any]) -> int | None:
    data = thing["data"]
    if "amount_minor" in data:
        return data["amount_minor"]
    totals = [line.get("total_minor") for line in data.get("items", [])]
    return sum(totals) if totals and all(totals) else None


def judge(each: dict[str, Any], card: dict[str, Any] | None, today) -> list[str]:
    """What is wrong with the card; empty when it is right."""
    things = (card or {}).get("things", [])
    wrong = []
    if [thing["kind"] for thing in things] != each["kinds"]:
        return [f"kinds are {[thing['kind'] for thing in things]}, expected {each['kinds']}"]
    if "amounts" in each:
        found = [_amount_of(thing) for thing in things]
        if found != each["amounts"]:
            wrong.append(f"amounts are {found}, expected {each['amounts']}")
    if "day_back" in each and things:
        want = (today - timedelta(days=each["day_back"])).isoformat()
        got = things[0]["data"].get("on") or today.isoformat()
        if got != want:
            wrong.append(f"day is {got}, expected {want}")
    if things and (card["ready"] is not each.get("ready", True)):
        wrong.append(f"ready is {card['ready']}, expected {each.get('ready', True)}")
    return wrong


@click.command("check-writing")
@click.option("--model", default=None, help="A model of the settings file. Default: the first.")
@click.option("--only", multiple=True, help="Only the sentence with this key. Can be repeated.")
@with_appcontext
def check_writing_command(model: str | None, only: tuple[str, ...]) -> None:
    """Tell the real AI service the test sentences. One or two calls each; nothing is saved."""
    file = json.loads(SENTENCES.read_text("utf-8"))
    wanted = [each for each in file["sentences"] if not only or each["key"] in only]
    if not wanted:
        raise click.ClickException("There is no sentence with this key.")
    owner_id = _owner_id()
    company_id = _company("write", file["business"], owner_id)
    results: list[tuple[dict[str, Any], list[str], Answered]] = []
    saved_anything = False
    with only_model(model) as name:
        click.echo(f"{name}\n")
        for each in wanted:
            with _open(company_id):
                today = today_in(db.session.get_one(Company, company_id))
                before = (
                    db.session.scalar(select(func.count()).select_from(WrittenDown)),
                    ledger.totals(company_id).cash_minor,
                )
                answered = ask(company_id, owner_id, each["text"])
                after = (
                    db.session.scalar(select(func.count()).select_from(WrittenDown)),
                    ledger.totals(company_id).cash_minor,
                )
            saved_anything = saved_anything or before != after
            wrong = judge(each, answered.card, today) if answered.text else ["no answer"]
            results.append((each, wrong, answered))
            click.echo(
                f"{'right' if not wrong else 'WRONG'}  {each['key']} ({each['language']}): "
                f"{answered.seconds:.1f} s, {answered.calls} calls"
            )
            if wrong:
                click.echo(in_ascii(f"       told: {each['text']}"))
                click.echo(in_ascii(f"       said: {answered.text}"))
                for line in wrong:
                    click.echo(in_ascii(f"       wrong: {line}"))
    right = sum(not wrong for _, wrong, _ in results)
    cost = sum(answered.cost_micros for *_, answered in results)
    calls = sum(answered.calls for *_, answered in results)
    click.echo(
        f"\n{right} of {len(results)} sentences right ({ENOUGH} are needed). "
        f"{calls} calls, about {cost / 1_000_000:.3f} US dollars.\n"
        f"Something was saved by the check: {'YES, that is a bug' if saved_anything else 'no'}."
    )
    if saved_anything:
        raise click.ClickException("The check saved something.")
