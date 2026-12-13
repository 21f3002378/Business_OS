"""``check-enquiries``: how well the real model reads what clients write (decision D72).

It compares each reading with the one written down in ``evals/enquiries.json``. No quote is
made, and nothing reaches the owner.
"""

from __future__ import annotations

import json
import uuid
from typing import Any

import click
from flask.cli import with_appcontext

from app.cli.ai import in_ascii
from app.cli.trial import ask_once, checks_company, only_model
from app.config import BACKEND_DIR
from app.core.hide import hide_contact_details
from app.packs.client_work.models import PriceItem
from app.packs.client_work.reading import read_text

ENQUIRIES = BACKEND_DIR / "evals" / "enquiries.json"


def load_enquiries() -> list[dict[str, Any]]:
    data = json.loads(ENQUIRIES.read_text("utf-8"))
    return [each | {"items": data["price_lists"][each["price_list"]]} for each in data["enquiries"]]


@click.command("check-enquiries")
@click.option("--model", default=None, help="A model of the settings file. Default: the first.")
@click.option(
    "--only", multiple=True, type=click.IntRange(1), help="Only this enquiry. Can be repeated."
)
@click.option(
    "--aside", is_flag=True, help="Also those that nobody looks at while the question is improved."
)
@click.option("--say", is_flag=True, help="Also show what was read in each text.")
@click.option(
    "--least",
    default=13,
    show_default=True,
    type=click.IntRange(0),
    help="How many of all enquiries must be read right.",
)
@with_appcontext
def check_enquiries_command(
    model: str | None, only: tuple[int, ...], aside: bool, say: bool, least: int
) -> None:
    """Read the test enquiries with the real AI service and compare. About one call each."""
    enquiries = load_enquiries()
    chosen = [
        (number, each)
        for number, each in enumerate(enquiries, 1)
        if (number in only if only else aside or not each.get("aside"))
    ]
    if not chosen:
        raise click.ClickException(f"There are {len(enquiries)} enquiries.")

    right = calls = cost = answered = not_asked = 0
    seconds = []
    with only_model(model) as name, checks_company() as (company, head):
        click.echo(f"{name}\n")
        for number, expected in chosen:
            items = [
                PriceItem(id=uuid.uuid4(), name=each["item"], unit=each["unit"])
                for each in expected["items"]
            ]
            text = hide_contact_details(expected["text"])
            asked = ask_once(
                company,
                head,
                lambda context, items=items, text=text: read_text(context, items, text),
                title="Check of an enquiry",
                input={"enquiry": number},
            )
            calls += asked.calls
            cost += asked.cost_micros
            if asked.stopped:
                click.echo(f"{number:>2}. NO ANSWER  {in_ascii(asked.stopped)}")
                # The next one would end the same way
                break
            answered += 1
            seconds.append(asked.seconds)
            mistakes, extra = compare(expected, asked.found)
            right += not mistakes
            not_asked += bool(extra)
            click.echo(
                f"{number:>2}. {'WRONG' if mistakes else 'right'}  {asked.seconds:4.1f} s, "
                f"{asked.calls} calls  {in_ascii(expected['text'])[:80]}"
            )
            for line in mistakes:
                click.echo(f"      {in_ascii(line)}")
            if say or mistakes:
                said = json.dumps(_in_short(asked.found), ensure_ascii=False)
                click.echo(in_ascii(f"      read: {said}"))

    average = sum(seconds) / len(seconds) if seconds else 0
    click.echo(
        f"\n{right} of {answered} enquiries are read right. {not_asked} have a line that the "
        f"client did not ask for.\n{calls} calls, {average:.1f} s on average, "
        f"${cost / 1_000_000:.4f} at paid prices. No quote was made."
    )
    if answered < len(chosen):
        raise click.ClickException(f"{len(chosen) - answered} enquiries got no answer.")
    if not_asked:
        raise click.ClickException("A quote must never have a line that nobody asked for.")
    if right < (len(chosen) if only else min(least, len(chosen))):
        raise click.ClickException("Not enough enquiries are read right.")


def compare(expected: dict[str, Any], found: dict[str, Any] | None) -> tuple[list[str], list[str]]:
    """What is different from the reading we wrote down, in words; and the lines that the
    client did not ask for."""
    if found is None:
        return ["could not be read"], []
    lines = {line["name"]: line["quantity"] for line in found["lines"]}
    extra = [name for name in lines if name not in expected["lines"]]
    mistakes = [f"{name} was not asked for" for name in extra]
    for name, quantity in expected["lines"].items():
        if name not in lines:
            mistakes.append(f"{name} is missing")
        elif lines[name] != str(quantity):
            mistakes.append(f"{name} should be {quantity}, not {lines[name]}")
    without = " / ".join(found["no_price"]).casefold()
    mistakes += [
        f"no price: {word} is missing" for word in expected["no_price"] if word not in without
    ]
    if without and not expected["no_price"]:
        mistakes.append("no price: the client asks for nothing like that")
    for key, what in (("asks_discount", "a lower price"), ("asks_date", "a date")):
        # Where the text can be understood in two ways, we wrote nothing down
        if key in expected and bool(found[key]) != expected[key]:
            mistakes.append(f"{'asks' if expected[key] else 'does not ask'} for {what}")
    return mistakes, extra


def _in_short(found: dict[str, Any] | None) -> dict[str, Any] | None:
    if found is None:
        return None
    return {
        "lines": {line["name"]: [line["quantity"], line["words"]] for line in found["lines"]}
    } | {key: found[key] for key in ("no_price", "asks_discount", "asks_date") if found[key]}
