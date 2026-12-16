"""``demo-fresh``: three sample companies with records up to today, for showing the app."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import click
from flask.cli import with_appcontext
from sqlalchemy import select

from app.core.errors import AppError
from app.core.history import Actor
from app.extensions import db
from app.models.company import Company, Membership
from app.scenarios.base import ScenarioError
from app.scenarios.loader import load_scenario
from app.scenarios.made_up import fill_company_with_records
from app.services import chat, posts
from app.services.companies import create_company, set_archived
from app.services.templates import get_template
from app.services.users import create_user, get_user_by_email

# What is made, in this order: (name, template, line of business). The first one has its
# own scenario; the other two get the made-up records of any business (D59).
MADE_UP = (
    ("Sharma Service Works (sample)", "service_firm", {"key": "projects", "label": "Projects"}),
    ("Pixel Forge Software (sample)", "software_firm", {"key": "software", "label": "Software"}),
)
STUDIO_DAYS = 60
# The posts a sample has on top of those of its template, by template
TEAMS = Path(__file__).resolve().parents[2] / "scenarios_data" / "made_up" / "demo_teams.json"


def _add_team(company: Company, template_key: str, *, actor: Actor) -> None:
    team = json.loads(TEAMS.read_text(encoding="utf-8")).get(template_key)
    if not team:
        return
    for key in team["ai"]:
        posts.add_ai_post(company.id, key, name=None, actor=actor)
    for key, name in team["people"].items():
        posts.mark_person(company.id, key, name=name, actor=actor)
    db.session.commit()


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
        company.settings = company.settings | {
            "business": {"lines": [line], "goods": [], "materials": []}
        }
        db.session.commit()
        _add_team(company, template_key, actor=actor)
        filled = fill_company_with_records(company.id, actor=actor)
        if filled is not None and filled.problems:
            raise AppError("; ".join(filled.problems), code="demo_not_in_order")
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
@with_appcontext
def demo_fresh_command(email: str, password: str | None, first: str) -> None:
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
        companies = make_demo(user.id, actor=actor, first=first)
    except (AppError, ScenarioError) as error:
        raise click.ClickException(str(error)) from error
    click.echo(f"Put away {away} old sample companies. Made:")
    for company in companies:
        click.echo(f"  {company.name}")
    seconds = (datetime.now(UTC) - started).total_seconds()
    zone = ZoneInfo("Asia/Kolkata")
    click.echo(f"Ready in {seconds:.0f} seconds ({datetime.now(zone):%d %b %Y}).")
