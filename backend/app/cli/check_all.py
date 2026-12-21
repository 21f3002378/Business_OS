"""``check-all``: every check with the real model, one table (S14-08).

It runs the check commands one after the other, reads the "N of M" line each prints, and
shows one table: the kind of work, how many were tried, how many were right, and what went
wrong. It costs real money (the model is called), so only a person starts it. Tests use
stand-in commands.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import click
from flask import current_app
from flask.cli import with_appcontext

from app.cli.ai import check_inventory_report_command
from app.cli.builder import check_builder_command
from app.cli.enquiries import check_enquiries_command
from app.cli.hiring import check_hiring_command
from app.cli.posts import check_post_command, exam_files
from app.cli.restock import check_restock_command
from app.cli.splits import check_splits_command
from app.cli.talk import check_talk_command
from app.cli.writing import check_writing_command

ONLINE_BAR = 0.98
NOT_ONLINE_BELOW = 0.95
_COUNT = re.compile(r"(\d+) of (\d+)")


@dataclass(frozen=True)
class Kind:
    label: str
    command: click.Command
    args: tuple[str, ...] = ()


KINDS: list[Kind] = [
    Kind("restock", check_restock_command, ("--runs", "5")),
    Kind("enquiries and quotes", check_enquiries_command),
    Kind("hiring sentences", check_hiring_command),
    Kind("split a job into pieces", check_splits_command),
    Kind("sentences to write down", check_writing_command),
    Kind("set-up of a company", check_builder_command),
    Kind("stock report", check_inventory_report_command, ("--runs", "5")),
    Kind("questions", check_talk_command, ("--section", "talk")),
    Kind("lost: she says what she can do", check_talk_command, ("--section", "lost")),
    Kind("how to do something", check_talk_command, ("--section", "how_to")),
    Kind("add people", check_talk_command, ("--section", "add_people")),
    Kind("must not become a card", check_talk_command, ("--section", "no_card")),
    Kind("about the company", check_talk_command, ("--section", "company")),
]
# One row for each exam of an ability or of a post, made from the files (S30-10)
for _exam in exam_files():
    _kind = "abilities" if _exam.parent.name == "abilities" else "posts"
    _args = ("--ability", _exam.stem) if _kind == "abilities" else (_exam.stem,)
    KINDS.append(Kind(f"{_kind[:-1]}: {_exam.stem.replace('_', ' ')}", check_post_command, _args))


@dataclass(frozen=True)
class Result:
    label: str
    tried: int
    right: int
    went_wrong: tuple[str, ...]
    failed_to_run: str = ""

    @property
    def wrong(self) -> int:
        return self.tried - self.right


def read_counts(output: str) -> tuple[int, int]:
    """Right and tried, added over every "N of M" of a command's summary."""
    summary = output.rsplit("\n\n", 1)[-1]
    # Not the line about how fast the answers came ("9 of 10 within 4 s")
    lines = [line for line in summary.splitlines() if " within " not in line]
    found = [(int(a), int(b)) for a, b in _COUNT.findall("\n".join(lines))]
    return sum(a for a, _ in found), sum(b for _, b in found)


def went_wrong(output: str) -> tuple[str, ...]:
    return tuple(
        line.strip()[:120]
        for line in output.splitlines()
        if line.strip().upper().startswith("WRONG") or "refused:" in line
    )[:3]


def run_kind(kind: Kind, model: str | None) -> Result:
    args = list(kind.args)
    if model and any(option.name == "model" for option in kind.command.params):
        args += ["--model", model]
    outcome = current_app.test_cli_runner().invoke(kind.command, args)
    right, tried = read_counts(outcome.output)
    if tried == 0:
        reason = (outcome.output.strip().splitlines() or ["no answer"])[-1][:120]
        return Result(kind.label, 0, 0, (), reason)
    return Result(kind.label, tried, right, went_wrong(outcome.output))


def table(results: list[Result]) -> str:
    lines = [
        "| Kind of work | Tried | Right | Wrong | What went wrong |",
        "| --- | --- | --- | --- | --- |",
    ]
    for each in results:
        said = each.failed_to_run or "; ".join(each.went_wrong) or "-"
        lines.append(f"| {each.label} | {each.tried} | {each.right} | {each.wrong} | {said} |")
    tried = sum(each.tried for each in results)
    right = sum(each.right for each in results)
    lines.append(f"| **All** | {tried} | {right} | {tried - right} | |")
    return "\n".join(lines)


def verdict(results: list[Result]) -> str:
    tried = sum(each.tried for each in results)
    right = sum(each.right for each in results)
    share = right / tried if tried else 0.0
    if any(each.failed_to_run for each in results):
        return "Some checks did not run. This is not a measurement."
    if share >= ONLINE_BAR:
        return f"{share:.1%} right: good enough to go online."
    if share >= NOT_ONLINE_BELOW:
        return f"{share:.1%} right: below the bar of 98 in 100. Repair first."
    return f"{share:.1%} right: below 95 in 100. Does not go online."


@click.command("check-all")
@click.option("--model", default=None, help="A model of the settings file. Default: the first.")
@click.option("--save", type=click.Path(dir_okay=False, path_type=Path), help="Write a file.")
@click.option("--skip", multiple=True, help="Leave out the kind with this label. Can be repeated.")
@with_appcontext
def check_all_command(model: str | None, save: Path | None, skip: tuple[str, ...]) -> None:
    """Run every check with the real AI service and show one table. This costs money."""
    results = []
    for kind in KINDS:
        if kind.label in skip:
            continue
        click.echo(f"{kind.label} ...")
        results.append(run_kind(kind, model))
    text = f"{table(results)}\n\n{verdict(results)}\n"
    click.echo(f"\n{text}")
    if save:
        save.write_text(text, encoding="utf-8")
