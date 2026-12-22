"""Command-line tools: ``flask --app wsgi <command>``. They call services only."""

from __future__ import annotations

import click
from flask import Flask
from flask.cli import with_appcontext

from app.cli.admin import make_admin_command, remove_admin_command
from app.cli.ai import check_inventory_report_command, check_models_command
from app.cli.backup import backup_db_command, backup_run_command, restore_db_command
from app.cli.builder import check_builder_command
from app.cli.businesses import write_businesses_command
from app.cli.check_all import check_all_command
from app.cli.demo import demo_fresh_command
from app.cli.enquiries import check_enquiries_command
from app.cli.hiring import check_hiring_command
from app.cli.load_test import load_test_companies_command
from app.cli.media import media_add_command, media_speakers_score_command
from app.cli.posts import check_post_command, export_wrong_command
from app.cli.restock import check_restock_command
from app.cli.scenarios import load_scenario_command, reconcile_command
from app.cli.splits import check_splits_command
from app.cli.talk import check_talk_command
from app.cli.team import check_team_command
from app.cli.writing import check_writing_command
from app.core.errors import AppError
from app.core.history import Actor
from app.services.accounts.users import create_user, get_user_by_email
from app.services.company.companies import create_company
from app.services.company.templates import get_template


@click.command("create-user")
@click.argument("email")
@click.password_option(
    "--password",
    envvar="BUSINESSOS_USER_PASSWORD",
    help="Asked for when not given (or set BUSINESSOS_USER_PASSWORD).",
)
@with_appcontext
def create_user_command(email: str, password: str) -> None:
    """Create a login that can sign in to the app."""
    try:
        user = create_user(email, password)
    except AppError as error:
        raise click.ClickException(error.message) from error
    click.echo(f"Created user {user.email} (id {user.id}).")


@click.command("seed-sample")
@click.argument("email")
@click.option(
    "--template",
    "template_key",
    default="product_maker",
    show_default=True,
    help="Company template to copy.",
)
@click.option("--name", default=None, help="Company name. Defaults to the template's sample name.")
@with_appcontext
def seed_sample_command(email: str, template_key: str, name: str | None) -> None:
    """Create a sample company (made-up data) owned by an existing user."""
    user = get_user_by_email(email)
    if user is None:
        raise click.ClickException(
            f"No user with email {email}. Create one first: flask --app wsgi create-user {email}"
        )
    try:
        template = get_template(template_key)
        company = create_company(
            owner_id=user.id,
            name=name or template.sample.company_name,
            template_key=template.key,
            is_sample=True,
            actor=Actor.system(),
        )
    except AppError as error:
        raise click.ClickException(error.message) from error
    click.echo(
        f"Created sample company {company.name!r} (id {company.id}) for {user.email}: "
        f"{len(template.departments)} departments, {len(template.members)} members."
    )


def register_cli(app: Flask) -> None:
    app.cli.add_command(create_user_command)
    app.cli.add_command(seed_sample_command)
    app.cli.add_command(load_scenario_command)
    app.cli.add_command(reconcile_command)
    app.cli.add_command(demo_fresh_command)
    app.cli.add_command(check_models_command)
    app.cli.add_command(check_inventory_report_command)
    app.cli.add_command(check_restock_command)
    app.cli.add_command(check_hiring_command)
    app.cli.add_command(check_builder_command)
    app.cli.add_command(check_team_command)
    app.cli.add_command(check_enquiries_command)
    app.cli.add_command(check_post_command)
    app.cli.add_command(export_wrong_command)
    app.cli.add_command(check_talk_command)
    app.cli.add_command(media_add_command)
    app.cli.add_command(media_speakers_score_command)
    app.cli.add_command(check_all_command)
    app.cli.add_command(check_splits_command)
    app.cli.add_command(backup_db_command)
    app.cli.add_command(backup_run_command)
    app.cli.add_command(load_test_companies_command)
    app.cli.add_command(restore_db_command)
    app.cli.add_command(check_writing_command)
    app.cli.add_command(write_businesses_command)
    app.cli.add_command(make_admin_command)
    app.cli.add_command(remove_admin_command)
