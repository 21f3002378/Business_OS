"""``load-test-companies``: many sample companies at once, and how long they make each other wait
(S14-12). Only sample companies, with made-up records, owned by one test login."""

from __future__ import annotations

import statistics
import time
from concurrent.futures import ThreadPoolExecutor

import click
from flask import current_app
from flask.cli import with_appcontext
from sqlalchemy import select

from app.core.history import Actor
from app.core.transaction import transaction
from app.extensions import db
from app.models.company import Company
from app.scenarios.made_up import check_everything, fill_company_with_records
from app.services.accounts.users import create_user, get_user_by_email
from app.services.company.companies import create_company
from app.services.records import ledger
from app.services.work.tasks import LEASE

PREFIX = "Load test"
MOST = 100


def _make(owner_id: int, count: int) -> list:
    actor = Actor.system()
    ids = []
    for number in range(1, count + 1):
        name = f"{PREFIX} {number:03d} (sample)"
        found = db.session.scalar(select(Company.id).where(Company.name == name))
        if found is None:
            with transaction():
                company = create_company(
                    owner_id=owner_id,
                    name=name,
                    template_key="product_maker",
                    is_sample=True,
                    actor=actor,
                )
                fill_company_with_records(company.id, actor=actor)
                found = company.id
        ids.append(found)
    return ids


def _open_one(app, company_id) -> float:
    """What the app reads when a company is opened. Returns seconds."""
    with app.app_context():
        started = time.monotonic()
        ledger.totals(company_id)
        check_everything(company_id)
        db.session.remove()
        return time.monotonic() - started


def _spread(seconds: list[float]) -> str:
    ordered = sorted(seconds)
    return (
        f"half {statistics.median(ordered):.2f} s, 9 of 10 "
        f"{ordered[min(len(ordered) - 1, int(len(ordered) * 0.9))]:.2f} s, "
        f"slowest {ordered[-1]:.2f} s"
    )


@click.command("load-test-companies")
@click.option("--count", default=20, show_default=True, type=click.IntRange(1, MOST))
@click.option("--threads", default=8, show_default=True, type=click.IntRange(1, 32))
@click.option("--email", default="load-test@example.com", show_default=True)
@with_appcontext
def load_test_companies_command(count: int, threads: int, email: str) -> None:
    """Make COUNT sample companies, open them one by one and then all at once."""
    user = get_user_by_email(email) or create_user(email, "tulip-lantern-river-2027")
    ids = _make(user.id, count)
    db.session.remove()
    app = current_app._get_current_object()  # noqa: SLF001  (threads need the real app)
    alone = [_open_one(app, each) for each in ids]
    started = time.monotonic()
    with ThreadPoolExecutor(threads) as pool:
        together = list(pool.map(lambda each: _open_one(app, each), ids))
    wall = time.monotonic() - started
    click.echo(f"{count} sample companies, opened one after the other: {_spread(alone)}")
    click.echo(f"All at once on {threads} threads: {_spread(together)}; in all {wall:.1f} s")
    click.echo(
        f"A lost worker is noticed after at most {LEASE.total_seconds() / 60:.0f} minutes "
        "plus one tick (the tick runs every minute)."
    )
