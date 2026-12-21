"""``load-scenario`` and ``reconcile``: made-up history, and whether records agree."""

from __future__ import annotations

import uuid
from datetime import date

import click
from flask.cli import with_appcontext

from app.core.checks import Check
from app.core.errors import AppError
from app.core.history import Actor
from app.core.money import format_money
from app.scenarios.base import ScenarioError
from app.scenarios.loader import DEFAULT_DAYS, DEFAULT_SEED, load_scenario
from app.scenarios.made_up import check_everything
from app.services.accounts.users import get_user_by_email
from app.services.company.companies import get_company
from app.services.records import ledger

MAX_PROBLEMS = 10


def _show_checks(checks: list[Check]) -> bool:
    """One line per check, then what is wrong. True when everything agrees."""
    width = max(len(check.name) for check in checks)
    click.echo(f"\n{'Check':<{width}}  Compared  Result")
    for check in checks:
        result = "OK" if check.ok else f"{len(check.problems)} PROBLEM(S)"
        click.echo(f"{check.name:<{width}}  {check.compared:>8}  {result}")
    for check in checks:
        for problem in check.problems[:MAX_PROBLEMS]:
            click.echo(f"  {check.name}: {problem}", err=True)
        hidden = len(check.problems) - MAX_PROBLEMS
        if hidden > 0:
            click.echo(f"  {check.name}: and {hidden} more", err=True)
    return all(check.ok for check in checks)


def _show_totals(company) -> None:
    totals = ledger.totals(company.id)
    for label, amount in (
        ("Cash", totals.cash_minor),
        ("  of it held for customers", totals.held_minor),
        ("Owed by customers", totals.owed_to_you_minor),
        ("Promised to suppliers", totals.promised_minor),
    ):
        # Plain ASCII: some Windows consoles cannot print the rupee sign
        click.echo(f"{label:<28}{format_money(amount, company.currency, ascii_only=True):>16}")


@click.command("load-scenario")
@click.argument("email")
@click.option("--scenario", default="candle_studio", show_default=True, help="Which business.")
@click.option("--days", default=DEFAULT_DAYS, show_default=True, help="Length of the history.")
@click.option("--seed", default=DEFAULT_SEED, show_default=True, help="Same seed, same history.")
@click.option(
    "--until",
    type=click.DateTime(["%Y-%m-%d"]),
    default=None,
    help="Last day of the history, for example 2026-12-13. Default: today.",
)
@with_appcontext
def load_scenario_command(email: str, scenario: str, days: int, seed: int, until) -> None:
    """Create a sample company with simulated history, owned by an existing user."""
    user = get_user_by_email(email)
    if user is None:
        raise click.ClickException(
            f"No user with email {email}. Create one first: flask --app wsgi create-user {email}"
        )
    last_day: date | None = until.date() if until else None
    click.echo(f"Simulating {days} days. This can take a minute.")
    try:
        loaded = load_scenario(
            user.id, scenario, days=days, seed=seed, until=last_day, actor=Actor.system()
        )
    except (AppError, ScenarioError) as error:
        raise click.ClickException(str(error)) from error

    summary = loaded.summary
    click.echo(f"Created {loaded.company.name!r} (id {loaded.company.id}) for {user.email}")
    click.echo(f"with made-up history from {loaded.start} to {loaded.end}, seed {seed}:")
    click.echo(
        f"{summary.orders} sales orders ({summary.delivered} delivered, "
        f"{summary.cancelled} cancelled), {summary.purchases} purchase orders, "
        f"{summary.pieces_made} pieces made.\n"
    )
    _show_totals(loaded.company)
    if not _show_checks(loaded.checks):
        raise click.ClickException("Stock and cash do not reconcile.")
    click.echo("\nStock and cash reconcile.")


@click.command("reconcile")
@click.argument("company_id", type=click.UUID)
@with_appcontext
def reconcile_command(company_id: uuid.UUID) -> None:
    """Check that a company's records agree with each other."""
    try:
        company = get_company(company_id)
    except AppError as error:
        raise click.ClickException(error.message) from error
    click.echo(f"{company.name}\n")
    _show_totals(company)
    if not _show_checks(check_everything(company.id)):
        raise click.ClickException("The records do not agree.")
    click.echo("\nAll records agree.")
