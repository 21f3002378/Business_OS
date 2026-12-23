"""Create a sample company from a scenario and fill it with simulated history."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select, update

from app.core.checks import Check
from app.core.errors import AppError, ValidationFailedError
from app.core.history import Actor, audit
from app.core.quantities import plain
from app.core.transaction import transaction
from app.extensions import db
from app.models.company import Company
from app.models.contact import Contact
from app.models.history import Event
from app.packs.inventory.reconcile import check_records
from app.packs.inventory.stock import ZERO, stock_levels
from app.scenarios.simulator import Simulator, Summary
from app.scenarios.spec import ScenarioSpec, load_spec
from app.services.company.companies import create_company, get_company, today_in
from app.services.company.templates import get_template
from app.services.records import ledger

DEFAULT_DAYS = 180
MAX_DAYS = 730
DEFAULT_SEED = 1


@dataclass(frozen=True)
class Loaded:
    company: Company
    summary: Summary
    checks: list[Check]
    start: date
    end: date

    @property
    def ok(self) -> bool:
        return all(check.ok for check in self.checks)


def load_scenario(
    owner_id: int,
    scenario_key: str,
    *,
    actor: Actor,
    days: int = DEFAULT_DAYS,
    seed: int = DEFAULT_SEED,
    until: date | None = None,
) -> Loaded:
    """A new sample company with ``days`` of history. All of it is saved, or nothing."""
    spec, archetype = load_spec(scenario_key)
    with transaction():
        company = create_company(
            owner_id=owner_id,
            name=_with_the_day(spec.company_name, archetype.template_key),
            template_key=archetype.template_key,
            is_sample=True,
            actor=actor,
        )
        return simulate_into(
            company.id, scenario_key, actor=actor, days=days, seed=seed, until=until
        )


def _with_the_day(name: str, template_key: str) -> str:
    """ "My Studio, 15 Dec (sample)": samples of different days are easy to tell apart."""
    today = datetime.now(ZoneInfo(get_template(template_key).defaults.timezone)).date()
    start, bracket, end = name.partition(" (sample)")
    return f"{start}, {today.day} {today:%b}{bracket}{end}"


def simulate_into(
    company_id: uuid.UUID,
    scenario_key: str,
    *,
    actor: Actor,
    days: int = DEFAULT_DAYS,
    seed: int = DEFAULT_SEED,
    until: date | None = None,
) -> Loaded:
    """Simulate inside an empty sample company. Real companies are refused."""
    if not 1 <= days <= MAX_DAYS:
        raise ValidationFailedError(f"Simulate between 1 and {MAX_DAYS} days.")
    spec, archetype = load_spec(scenario_key)
    with transaction():
        company = get_company(company_id)
        if not company.is_sample:
            raise AppError(
                "Sample data can only be loaded into a sample company.",
                code="not_a_sample",
                status=409,
            )
        contacts = select(func.count()).select_from(Contact)
        if db.session.scalar(contacts.where(Contact.company_id == company.id)):
            raise AppError("This sample company already has records.", code="not_empty", status=409)
        today = today_in(company)
        end = until or today
        if end > today:
            raise ValidationFailedError("The simulated history cannot end in the future.")
        start = end - timedelta(days=days - 1)
        simulator = Simulator(
            company.id, spec, archetype, start=start, end=end, seed=seed, actor=actor
        )
        simulator.run()
        _social(company.id, spec, simulator.item_ids, actor=actor)

        mark_as_old_news(company.id)
        about = {"key": spec.key, "version": spec.version, "seed": seed, "days": days}
        company.settings = company.settings | {"scenario": about | {"until": end.isoformat()}}
        if spec.office_goods:
            company.settings = company.settings | {"looks": {"office_goods": spec.office_goods}}
        audit(
            company.id,
            "scenario.loaded",
            actor=actor,
            target_type="company",
            target_id=company.id,
            details=about,
        )
        db.session.flush()
        checks = [*compare_with_book(simulator), *check_records(company.id)]
    return Loaded(company, simulator.summary, checks, start, end)


def _social(
    company_id: uuid.UUID, spec: ScenarioSpec, item_ids: dict[str, uuid.UUID], *, actor: Actor
) -> None:
    """The lines "About this product" and the settings of the Posts page (S46-13). No plan is
    made: the owner adds the team and presses Plan the month."""
    from app.packs.social import material
    from app.packs.social import settings as social_settings

    if spec.social is None:
        return
    for product in spec.products:
        if product.about:
            material.set_about(company_id, item_ids[product.key], product.about, actor=actor)
    values = dict(spec.social.settings)
    if spec.social.goal_product:
        values["goal_item_id"] = str(item_ids[spec.social.goal_product])
    social_settings.sample_settings(company_id, values, actor=actor)


def mark_as_old_news(company_id: uuid.UUID) -> None:
    """The dispatcher must not react to simulated history (decision D23)."""
    db.session.flush()
    db.session.execute(
        update(Event)
        .where(Event.company_id == company_id, Event.dispatched_at.is_(None))
        .values(dispatched_at=func.now())
        .execution_options(synchronize_session=False)
    )


def compare_with_book(simulator: Simulator) -> list[Check]:
    """The services' totals against the simulator's own, separate count."""
    book = simulator.book
    totals = ledger.totals(simulator.company_id)
    money = Check("The simulator's own count of money")
    for what, mine, theirs in (
        ("cash", book.cash, totals.cash_minor),
        ("held for customers", book.held, totals.held_minor),
        ("owed by customers", book.owed, totals.owed_to_you_minor),
        ("promised to suppliers", book.promised, totals.promised_minor),
    ):
        money.expect(mine == theirs, f"{what}: the ledger says {theirs}, the simulator {mine}")

    levels = stock_levels(simulator.company_id)
    stock = Check("The simulator's own count of stock")
    for key, item_id in simulator.item_ids.items():
        mine, theirs = book.stock.get(key, ZERO), levels.get(item_id, ZERO)
        stock.expect(
            mine == theirs, f"{key}: stock says {plain(theirs)}, the simulator {plain(mine)}"
        )
    return [money, stock]
