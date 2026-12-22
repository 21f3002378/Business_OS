"""``demo-fresh``: three sample companies with records up to today, for showing the app; or,
with ``--template``, one sample with orders at every point (S34-03)."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

import click
from flask import current_app
from flask.cli import with_appcontext
from sqlalchemy import select

from app.core.errors import AppError
from app.core.history import Actor
from app.engine.catalog.paths import catalog_file
from app.engine.gateway.adapters.fake import FakeAdapter, fill
from app.extensions import db
from app.models.company import Company, Membership
from app.scenarios import client_orders
from app.scenarios.base import ScenarioError
from app.scenarios.loader import load_scenario
from app.services.accounts.users import create_user, get_user_by_email
from app.services.company import samples
from app.services.company.companies import create_company, set_archived
from app.services.company.templates import get_template
from app.services.talk import chat

# What is made, in this order: (name, template, line of business). The first one has its
# own scenario; the other two get the made-up records of any business (D59).
MADE_UP = (
    ("Sharma Service Works (sample)", "service_firm", {"key": "projects", "label": "Projects"}),
    ("Pixel Forge Software (sample)", "software_firm", {"key": "software", "label": "Software"}),
)
STUDIO_DAYS = 60


FAKE_ROUTES = catalog_file("models", "fake_routes.json")


@contextmanager
def stand_in(answer: Callable[..., Any]) -> Iterator[None]:
    """Every model call is answered by ``answer`` through the stand-in model; nothing reaches
    a real model. ``None`` from ``answer`` gives the stand-in's own simplest answer."""
    before_routes = current_app.config["MODEL_ROUTES_FILE"]
    before_script = FakeAdapter.script

    def script(request, route):
        said = answer(request, route)
        if said is not None:
            return said
        return fill(request.output_schema) if request.output_schema else ""

    current_app.config["MODEL_ROUTES_FILE"] = FAKE_ROUTES
    FakeAdapter.script = staticmethod(script)  # type: ignore[assignment]
    try:
        yield
    finally:
        current_app.config["MODEL_ROUTES_FILE"] = before_routes
        FakeAdapter.script = before_script  # type: ignore[assignment]


def make_orders_sample(owner_id: int, name: str) -> Company:
    """The sample of this name (the ``scenarios`` catalog (``made_up/orders/``)), for this login."""
    return client_orders.OrdersSample(owner_id, client_orders.read(name), stand_in).make()


def put_away_old_samples(owner_id: int, *, actor: Actor) -> int:
    """Archive the sample companies this login owns. A real company is never touched."""
    ids = db.session.scalars(
        select(Company.id)
        .join(Membership, Membership.company_id == Company.id)
        .where(
            Membership.user_id == owner_id,
            Membership.role == "owner",
            Company.is_sample,
            Company.archived_at.is_(None),
        )
    ).all()
    for company_id in ids:
        set_archived(company_id, True, actor=actor)
    return len(ids)


def make_demo(owner_id: int, *, actor: Actor, first: str) -> list[Company]:
    """The three samples, with history up to today."""
    made = [load_scenario(owner_id, first, days=STUDIO_DAYS, actor=actor).company]
    for name, template_key, line in MADE_UP:
        template = get_template(template_key)
        company = create_company(
            owner_id=owner_id,
            name=name,
            template_key=template.key,
            is_sample=True,
            actor=actor,
        )
        samples.fill_ready_sample(company, actor=actor, line=line)
        made.append(company)
    for company in made:
        chat.lines_from_saved_events(company.id)
    return made


@click.command("demo-fresh")
@click.argument("email")
@click.option(
    "--password",
    envvar="BUSINESSOS_USER_PASSWORD",
    default=None,
    help="Only needed when the login does not exist yet (or set BUSINESSOS_USER_PASSWORD).",
)
@click.option("--first", default="candle_studio", show_default=True, help="Scenario of the first.")
@click.option(
    "--template",
    type=click.Choice(client_orders.names()),
    default=None,
    help="Only this sample, with an order at every point (no model is asked).",
)
@with_appcontext
def demo_fresh_command(email: str, password: str | None, first: str, template: str | None) -> None:
    """Put the old sample companies of this login away and make new ones up to today."""
    started = datetime.now(UTC)
    user = get_user_by_email(email)
    try:
        if user is None:
            if not password:
                raise click.ClickException(
                    f"No login for {email}. Give the password with BUSINESSOS_USER_PASSWORD "
                    "(it is never printed or saved)."
                )
            user = create_user(email, password)
            click.echo(f"Made the login {user.email}.")
        actor = Actor.system()
        away = put_away_old_samples(user.id, actor=actor)
        if template:
            companies = [make_orders_sample(user.id, template)]
        else:
            companies = make_demo(user.id, actor=actor, first=first)
    except (AppError, ScenarioError) as error:
        raise click.ClickException(str(error)) from error
    click.echo(f"Put away {away} old sample companies. Made:")
    for company in companies:
        click.echo(f"  {company.name}")
    seconds = (datetime.now(UTC) - started).total_seconds()
    zone = ZoneInfo("Asia/Kolkata")
    click.echo(f"Ready in {seconds:.0f} seconds ({datetime.now(zone):%d %b %Y}).")
