"""Made-up records for a sample company that its owner described (decision D59).

The names come from what the owner wrote; quantities, prices and dates come from our file.
With stock, the existing simulator runs a small business. Every other line of business gets
customers, bills and payments. Everything goes through the same services as real records, so it
has its audit rows, and a real company is always refused.
"""

from __future__ import annotations

import random
import uuid
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from functools import partial
from typing import Annotated, Any, Literal, Self

from pydantic import Field, model_validator
from sqlalchemy import exists, select

from app.core.checks import Check
from app.core.errors import AppError
from app.core.history import Actor, audit
from app.core.scope import scoped
from app.core.task_kinds import TaskContext, TaskKind
from app.core.transaction import transaction
from app.engine.packs import enabled_packs
from app.extensions import db
from app.models.company import Company
from app.models.contact import Contact
from app.models.org import AT_WORK, Member
from app.models.work import Workflow
from app.packs.client_work import pack as client_work
from app.packs.client_work.enquiries import add_enquiry
from app.packs.client_work.figures import Wanted, count_of, work_out
from app.packs.client_work.invoices import InvoiceIn, send_invoice
from app.packs.client_work.jobs import answer_quote, bills_for, mark_part_done, parts_of
from app.packs.client_work.letter import PLAIN, put_together
from app.packs.client_work.models import PriceItem
from app.packs.client_work.prices import add_price_item
from app.packs.client_work.quotes import QuoteIn, send_quote
from app.packs.client_work.reconcile import check_jobs
from app.packs.inventory import pack as inventory
from app.packs.inventory.reconcile import check_records
from app.scenarios.archetype import Archetype
from app.scenarios.base import Key, Name, Strict, Text, read_file
from app.scenarios.loader import compare_with_book, mark_as_old_news
from app.scenarios.simulator import Simulator
from app.scenarios.spec import (
    Amount,
    Customer,
    Days,
    Email,
    HalfPayment,
    MissedRestock,
    MonthlyCost,
    QuantityText,
    ScenarioSpec,
    UnitName,
    check_spec,
)
from app.services.company.companies import get_company, today_in
from app.services.records import ledger
from app.services.records.contacts import create_contact
from app.services.work import tasks

FILL_RECORDS = "org.fill_records"
FILE = "any_business"
# One made-up history for everybody: what is different is the business, and the day
SEED = 7
SETTING = "made_up_records"
FIRST_DAY = "First day of work"
QUOTE_WORKFLOW = "quote"


class MaterialSlot(Strict):
    name: Name
    unit: UnitName
    reorder_days: Days
    reorder_at: QuantityText
    opening_stock: QuantityText
    price_minor: Amount
    min_quantity: QuantityText
    # How much of it one product needs
    per_piece: QuantityText
    is_packaging: bool = False
    # Only there when the owner named enough things
    only_if_named: bool = False


class ProductSlot(Strict):
    name: Name
    sale_price_minor: Amount
    popularity: int = Field(ge=1, le=100)
    keep_ready: int = Field(ge=0)
    batch_size: int = Field(ge=1)
    opening_stock: int = Field(ge=0)
    only_if_named: bool = False
    never_named: bool = False


class StockWay(Strict):
    """How a line of business uses its stock."""

    line: Key
    materials_from: Literal["materials", "goods"]
    material_name: str = "{name}"
    recipe: Literal["all_in_each", "one_for_one"]
    materials: list[MaterialSlot] = Field(min_length=1)
    always: list[MaterialSlot] = Field(default_factory=list)
    products: list[ProductSlot] = Field(min_length=1)


class SupplierSlot(Strict):
    key: Key
    name: Name
    email: Email
    lead_days: Days
    pay_after_days: int = Field(ge=0)
    is_backup: bool = False
    sells: Literal["materials", "packaging", "everything"]
    percent_dearer: int = Field(default=0, ge=0, le=100)


class Stock(Strict):
    orders_per_day: float = Field(gt=0)
    pieces_made_per_day: int = Field(ge=1)
    ways: list[StockWay] = Field(min_length=1)
    suppliers: list[SupplierSlot] = Field(min_length=1)
    customers: list[Customer] = Field(min_length=1)
    incidents: list[HalfPayment | MissedRestock]


class Bill(Strict):
    """What customers of one line of business pay for, and how often."""

    line: Key
    what: Name
    price_minor: Amount
    every_days: Days
    customers: int = Field(ge=1)


class Late(Strict):
    customers: int = Field(ge=1)
    pay_nothing_for_days: Days
    agreed_days: Days


class WorkSlot(Strict):
    """A line of the price list. The first ones get the names of what the owner sells."""

    key: Key
    name: Annotated[str, Field(min_length=1, max_length=80)]
    unit: Annotated[str, Field(min_length=1, max_length=20)]
    price_minor: Amount
    only_if_named: bool = False
    never_named: bool = False


class PastJob(Strict):
    """One client from the enquiry on. Every number is "so many days before the last day", and
    what is not there has not happened yet."""

    client: Name
    email: Email
    lines: dict[Key, int] = Field(min_length=1)
    asked: int
    quoted: int | None = None
    accepted: int | None = None
    # The parts after the start, in their order
    done: list[int] = Field(default_factory=list)
    # The invoices in their order. An invoice goes out on the day its part is done
    paid: list[int] = Field(default_factory=list)

    @model_validator(mode="after")
    def in_order(self) -> Self:
        days = [self.asked, self.quoted, self.accepted, *self.done]
        there = [day for day in days if day is not None]
        if days[: len(there)] != there or there != sorted(there, reverse=True) or there[-1] < 0:
            raise ValueError(f"{self.client}: the days are not in order")
        invoiced = there[2:]
        if len(self.paid) > len(invoiced) or any(
            not 0 <= paid <= day for day, paid in zip(invoiced, self.paid, strict=False)
        ):
            raise ValueError(f"{self.client}: paid before there was an invoice")
        return self


class Projects(Strict):
    """Work for clients, in a company that has the pages for it."""

    line: Key
    price_list: list[WorkSlot] = Field(min_length=1)
    # What the lines of the price list are called in one line of business: {line: {key: name}}
    names_by_line: dict[str, dict[str, str]] = Field(default_factory=dict)
    # {work} becomes the lines of the price list
    enquiry: Text
    jobs: list[PastJob] = Field(min_length=1)

    @model_validator(mode="after")
    def only_lines_that_are_always_there(self) -> Self:
        always = {slot.key for slot in self.price_list if not slot.only_if_named}
        for job in self.jobs:
            if not set(job.lines) <= always:
                raise ValueError(f"{job.client}: a line is not always in the price list")
        return self


class MadeUp(Strict):
    key: Key
    version: int = Field(ge=1)
    archetype: Key
    days: Days
    opening_cash_minor: Amount
    monthly_costs: list[MonthlyCost]
    bills: list[Bill] = Field(min_length=1)
    bills_are_paid_after_days: tuple[int, int]
    late: Late
    people: list[Name] = Field(min_length=1)
    stock: Stock
    projects: Projects

    @model_validator(mode="after")
    def inside_the_days(self) -> Self:
        if max(job.asked for job in self.projects.jobs) >= self.days:
            raise ValueError("a job starts before the first day")
        return self


@dataclass
class Filled:
    start: date
    end: date
    checks: list[Check] = field(default_factory=list)

    @property
    def problems(self) -> list[str]:
        return [f"{check.name}: {text}" for check in self.checks for text in check.problems]


def made_up_data() -> tuple[MadeUp, Archetype]:
    data = read_file("made_up", FILE, MadeUp)
    return data, read_file("archetypes", data.archetype, Archetype)


# --- Filling a company --------------------------------------------------------------------


def is_empty(company_id: uuid.UUID) -> bool:
    contacts = select(Contact.id).where(Contact.company_id == company_id)
    return not db.session.scalar(select(exists(contacts)))


def fill_company_with_records(
    company_id: uuid.UUID, *, actor: Actor, until: date | None = None
) -> Filled | None:
    """The last weeks of a made-up business, all of it or nothing. None: it was done before."""
    data, archetype = made_up_data()
    with transaction():
        # One after the other, so that two of these never fill it twice
        company = db.session.scalars(
            select(Company)
            .where(Company.id == company_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).one()
        if not company.is_sample:
            raise AppError(
                "Made-up records can only go into a sample company.",
                code="not_a_sample",
                status=409,
            )
        if SETTING in company.settings:
            return None
        if not is_empty(company_id):
            raise AppError("This company already has records.", code="not_empty", status=409)

        end = until or today_in(company)
        filled = Filled(start=end - timedelta(days=data.days - 1), end=end)
        about = company.settings.get("business", {})
        lines = [line["key"] for line in about.get("lines", [])]
        packs = enabled_packs(company_id)
        way = _stock_way(data, lines) if inventory.PACK.key in packs else None
        # Jobs with quotes and invoices take the place of plain bills
        # A software firm works in jobs with quotes too (its line has bills as well)
        job_lines = {data.projects.line, "software"}
        with_jobs = client_work.PACK.key in packs and bool(job_lines & set(lines))
        if way:
            simulator = Simulator(
                company_id,
                check_spec(stock_spec(data, way, about), archetype),
                archetype,
                start=filled.start,
                end=filled.end,
                seed=SEED,
                actor=actor,
            )
            simulator.run()
            db.session.flush()
            filled.checks += compare_with_book(simulator)
        # The clients who get bills are the clients of the jobs: one list
        no_bills = {way.line if way else None, *(job_lines if with_jobs else ())}
        _Bills(company_id, data, about, filled, actor, with_costs=way is None).write(
            [line for line in lines if line not in no_bills]
        )
        if with_jobs:
            # In a company with stock, the goods are in the storeroom already
            named = [] if way else about.get("goods", [])
            write_jobs(company_id, data, named, lines=lines, until=end, actor=actor)

        mark_as_old_news(company_id)
        made = {"version": data.version, "days": data.days, "until": end.isoformat()}
        company.settings = company.settings | {SETTING: made}
        audit(
            company_id,
            "company.filled_with_made_up_records",
            actor=actor,
            target_type="company",
            target_id=company_id,
            details=made,
        )
        db.session.flush()
        filled.checks += check_everything(company_id)
        if filled.problems:
            # Better no records than records that do not agree
            raise RuntimeError("; ".join(filled.problems))
    return filled


def check_everything(company_id: uuid.UUID) -> list[Check]:
    """Every check that fits this company."""
    checks = check_records(company_id)
    if client_work.PACK.key in enabled_packs(company_id):
        checks += check_jobs(company_id)
    return checks


def _stock_way(data: MadeUp, lines: list[str]) -> StockWay:
    """The first line of business that uses stock; a business without one uses spare parts."""
    ways = data.stock.ways
    return next((way for way in ways if way.line in lines), ways[-1])


def _subject(label: str) -> str:
    """What is sold or done in a line of business, when the owner named it."""
    return label.partition(": ")[2]


def stock_spec(data: MadeUp, way: StockWay, about: dict[str, Any]) -> ScenarioSpec:
    """A scenario for the simulator, with the owner's goods and materials in it."""
    sold = [_subject(line["label"]) for line in about.get("lines", []) if line["key"] == way.line]
    about = {**about, "goods": about.get("goods") or [what for what in sold if what][:1]}
    goods, named = about["goods"], about.get(way.materials_from, [])
    materials = _with_names(way.materials, named, way.material_name) + [
        (slot, slot.name) for slot in way.always
    ]
    products = _with_names(way.products, goods, "{name}")
    keys = [f"material_{number}" for number in range(1, len(materials) + 1)]

    def recipe(number: int) -> list[dict[str, str]]:
        return [
            {"material": key, "quantity": slot.per_piece, "unit": slot.unit}
            for index, (key, (slot, _)) in enumerate(zip(keys, materials, strict=True))
            if way.recipe == "all_in_each" or index == min(number, len(keys) - 1)
        ]

    def offers(supplier: SupplierSlot) -> list[dict[str, Any]]:
        return [
            {
                "material": key,
                "price_minor": slot.price_minor * (100 + supplier.percent_dearer) // 100,
                "min_quantity": slot.min_quantity,
            }
            for key, (slot, _) in zip(keys, materials, strict=True)
            if supplier.sells == "everything"
            or (supplier.sells == "packaging") == slot.is_packaging
        ]

    stock = data.stock
    return ScenarioSpec(
        key=data.key,
        version=data.version,
        archetype=data.archetype,
        seed_line="made up for a described business",
        company_name="Any business",
        description="Made up for a described business",
        team=[{"name": "Owner", "job": "Owner"}],
        opening_cash_minor=data.opening_cash_minor,
        orders_per_day=stock.orders_per_day,
        pieces_made_per_day=stock.pieces_made_per_day,
        materials=[
            {
                "key": key,
                "name": name,
                **slot.model_dump(
                    include={"unit", "reorder_days", "reorder_at", "opening_stock", "is_packaging"}
                ),
            }
            for key, (slot, name) in zip(keys, materials, strict=True)
        ],
        products=[
            {
                "key": f"product_{number + 1}",
                "name": name,
                "recipe": recipe(number),
                **slot.model_dump(exclude={"name", "only_if_named", "never_named"}),
            }
            for number, (slot, name) in enumerate(products)
        ],
        suppliers=[
            {
                **supplier.model_dump(exclude={"sells", "percent_dearer"}),
                "offers": offers(supplier),
            }
            for supplier in stock.suppliers
            if offers(supplier)
        ],
        customers=[customer.model_dump() for customer in stock.customers],
        monthly_costs=[cost.model_dump() for cost in data.monthly_costs],
        incidents=[incident.model_dump() for incident in stock.incidents],
        expectations={"must_exist": ["finance"], "must_not_exist": ["nothing"]},
    )


def _with_names(slots: list, named: list[str], pattern: str) -> list[tuple[Any, str]]:
    """Each slot with the owner's word for it. The first slot is always there."""
    found = []
    for index, slot in enumerate(slots):
        own = (
            named[index] if index < len(named) and not getattr(slot, "never_named", False) else None
        )
        if own or not slot.only_if_named:
            found.append((slot, pattern.format(name=_capital(own)) if own else slot.name))
    return found


def _capital(text: str) -> str:
    return text[0].upper() + text[1:]


class _Bills:
    """Customers who get bills and pay them, except for a few who are late."""

    def __init__(
        self,
        company_id: uuid.UUID,
        data: MadeUp,
        about: dict[str, Any],
        filled: Filled,
        actor: Actor,
        *,
        with_costs: bool,
    ) -> None:
        self.company_id, self.data, self.filled, self.actor = company_id, data, filled, actor
        self.with_costs = with_costs
        self.labels = {line["key"]: line["label"] for line in about.get("lines", [])}
        self.random = random.Random(SEED)
        self.names = iter(data.people)

    def write(self, lines: list[str]) -> None:
        # (day, order, what happens): the records are written in the order of their days
        plan: list[tuple[date, int, Any]] = []
        if self.with_costs:
            plan += self._costs()
        for bill in self.data.bills:
            if bill.line in lines:
                plan += self._bills(bill, late=self.data.late.customers)
        for _, _, happens in sorted(plan, key=lambda each: each[:2]):
            happens()

    def _days(self) -> list[date]:
        count = (self.filled.end - self.filled.start).days + 1
        return [self.filled.start + timedelta(days=number) for number in range(count)]

    def _costs(self) -> list[tuple[date, int, Any]]:
        def opening() -> None:
            ledger.record_income(
                self.company_id,
                self.data.opening_cash_minor,
                category="owner_funds",
                on=self.filled.start,
                description="Opening balance from the owner",
                actor=self.actor,
            )

        def pay(cost: MonthlyCost, day: date) -> None:
            ledger.record_expense(
                self.company_id,
                cost.amount_minor,
                category=cost.category,
                on=day,
                description=cost.description,
                actor=self.actor,
            )

        return [
            (self.filled.start, -1, opening),
            *(
                (day, index, lambda cost=cost, day=day: pay(cost, day))
                for day in self._days()
                for index, cost in enumerate(self.data.monthly_costs)
                if cost.day == day.day
            ),
        ]

    def _bills(self, bill: Bill, *, late: int) -> list[tuple[date, int, Any]]:
        label = self.labels.get(bill.line, "")
        # "Teaches: pottery classes" becomes "Pottery classes, monthly fee"
        subject = _subject(label)
        text = _capital(f"{subject}, {bill.what}" if subject else bill.what)
        plan = []
        for number in range(bill.customers):
            name = next(self.names, None)
            if name is None:
                break
            is_late = number < late
            contact = create_contact(
                self.company_id,
                kind="customer",
                name=name,
                email=f"customer{self._next_number()}@example.com",
                actor=self.actor,
                extra={"pay_within_days": self.data.late.agreed_days},
            )
            # Everybody starts on another day
            first = self.filled.start + timedelta(days=self.random.randrange(bill.every_days))
            day = first
            while day <= self.filled.end:
                plan += self._one_bill(contact.id, bill, text, day, is_late=is_late)
                day += timedelta(days=bill.every_days)
        return plan

    _numbers = 0

    def _next_number(self) -> int:
        self._numbers += 1
        return self._numbers

    def _one_bill(
        self, contact_id: uuid.UUID, bill: Bill, text: str, day: date, *, is_late: bool
    ) -> list[tuple[date, int, Any]]:
        wait = self.random.randint(*self.data.bills_are_paid_after_days)
        paid_on = day + timedelta(days=wait)
        stops = self.filled.end - timedelta(days=self.data.late.pay_nothing_for_days)
        pays = paid_on <= self.filled.end and not (is_late and day >= stops)
        about = {"category": "sales", "description": text, "actor": self.actor}
        entry: dict[str, uuid.UUID] = {}

        def owe() -> None:
            entry["id"] = ledger.record_receivable(
                self.company_id, bill.price_minor, contact_id=contact_id, on=day, **about
            ).id

        def pay() -> None:
            ledger.receive_payment(
                self.company_id,
                entry["id"],
                bill.price_minor,
                on=paid_on,
                description=f"Payment: {text}",
                actor=self.actor,
            )

        # On the same day the bill comes before its payment
        return [(day, 10, owe), *([(paid_on, 20, pay)] if pays else [])]


# --- Work for clients ---------------------------------------------------------------------


def write_jobs(
    company_id: uuid.UUID,
    data: MadeUp,
    named: list[str],
    *,
    lines: list[str],
    until: date,
    actor: Actor,
) -> None:
    """A price list, and clients at every point between the enquiry and the last payment."""
    by_line = data.projects.names_by_line
    # Only while the owner named nothing: their own words come first
    words = {} if named else next((by_line[line] for line in lines if line in by_line), {})
    slots = [
        slot.model_copy(update={"name": words.get(slot.key, slot.name)})
        for slot in data.projects.price_list
    ]
    items = {
        slot.key: add_price_item(
            company_id, name=name, unit=slot.unit, price_minor=slot.price_minor, actor=actor
        )
        for slot, name in _price_list(slots, named)
    }
    plan: list[tuple[date, int, Any]] = []
    for job in data.projects.jobs:
        plan += _PastJob(
            company_id,
            job,
            items,
            until,
            actor,
            enquiry=data.projects.enquiry,
            pay_within_days=data.late.agreed_days,
        ).plan()
    # In the order of the days, because quotes and invoices are numbered
    for _, _, happens in sorted(plan, key=lambda each: each[:2]):
        happens()


def _price_list(slots: list[WorkSlot], named: list[str]) -> list[tuple[WorkSlot, str]]:
    own: dict[str, str] = {}
    for name in named:
        own.setdefault(name.casefold(), " ".join(name.split())[:80].strip())
    found: dict[str, tuple[WorkSlot, str]] = {}
    for slot, name in _with_names(slots, list(own.values()), "{name}"):
        # What the owner named can be the same as one of our own words
        found.setdefault(name.casefold(), (slot, name))
    there = {slot.key for slot, _ in found.values()}
    missing = [s for s in slots if s.key not in there and not s.only_if_named]
    return [*found.values(), *((slot, f"{slot.name}, other") for slot in missing)]


class _PastJob:
    """What happened with one client, through the same services as in real life."""

    def __init__(
        self,
        company_id: uuid.UUID,
        job: PastJob,
        items: dict[str, PriceItem],
        until: date,
        actor: Actor,
        *,
        enquiry: str,
        pay_within_days: int,
        contacts: dict[str, uuid.UUID] | None = None,
    ) -> None:
        """``enquiry``: the client's words, {work} becomes the lines. ``contacts``: clients that
        are there already, by name; a client who is not there is added to it."""
        self.company_id, self.job, self.items = company_id, job, items
        self.until, self.actor = until, actor
        self.enquiry, self.pay_within_days = enquiry, pay_within_days
        self.contacts = {} if contacts is None else contacts
        self.enquiry_id: uuid.UUID | None = None
        self.quote_id: uuid.UUID | None = None

    def plan(self) -> list[tuple[date, int, Any]]:
        job = self.job
        # (days before the end, what comes first on the same day, what happens)
        steps: list[tuple[int | None, int, Any]] = [
            (job.asked, 0, self._asks),
            (job.quoted, 1, self._is_quoted),
            (job.accepted, 2, self._says_yes),
            *((day, 3, partial(self._part_is_done, number)) for number, day in enumerate(job.done)),
            *((day, 4, partial(self._pays, number)) for number, day in enumerate(job.paid)),
        ]
        return [
            (self.until - timedelta(days=ago), order, partial(step, self._day(ago)))
            for ago, order, step in steps
            if ago is not None
        ]

    def _day(self, ago: int) -> date:
        return self.until - timedelta(days=ago)

    def _asks(self, on: date) -> None:
        work = ", ".join(
            f"{self.items[key].name} ({count_of(Decimal(number), self.items[key].unit)})"
            for key, number in self.job.lines.items()
        )
        if self.job.client not in self.contacts:
            self.contacts[self.job.client] = create_contact(
                self.company_id,
                kind="client",
                name=self.job.client,
                email=self.job.email,
                actor=self.actor,
                extra={"pay_within_days": self.pay_within_days},
            ).id
        enquiry, _ = add_enquiry(
            self.company_id,
            client=self.contacts[self.job.client],
            text=self.enquiry.format(work=work),
            actor=self.actor,
            on=on,
        )
        self.enquiry_id = enquiry.id

    def _is_quoted(self, on: date) -> None:
        quotes = scoped(Workflow, self.company_id).where(Workflow.key == QUOTE_WORKFLOW)
        settings = db.session.scalars(quotes).one().definition["settings"]
        company = get_company(self.company_id)
        figures = work_out(
            {item.id: item for item in self.items.values()},
            [Wanted(self.items[key].id, Decimal(n)) for key, n in self.job.lines.items()],
            discount_percent=0,
            half_and_half_up_to_minor=settings["half_and_half_up_to_minor"],
            valid_until=on + timedelta(days=settings["valid_days"]),
        )
        letter = put_together(
            figures,
            PLAIN,
            client=self.job.client,
            company=company.name,
            currency=company.currency,
            no_price=[],
        )
        saved = send_quote(
            self.company_id,
            QuoteIn(
                enquiry_id=self.enquiry_id,
                lines=[
                    {"item_id": li.item_id, "quantity": li.quantity, "price_minor": li.price_minor}
                    for li in figures.lines
                ],
                discount_percent=0,
                total_minor=figures.total_minor,
                parts=[{"key": key, "amount_minor": amount} for key, amount in figures.parts],
                valid_until=figures.valid_until,
                letter=letter,
            ),
            self.actor,
            on=on,
        )
        self.quote_id = uuid.UUID(saved["quote_id"])

    def _says_yes(self, on: date) -> None:
        answer_quote(self.company_id, self.quote_id, "accepted", actor=self.actor, on=on)
        self._invoice(0, on)

    def _part_is_done(self, number: int, on: date) -> None:
        part = parts_of(self.company_id, self.quote_id)[number + 1]
        mark_part_done(self.company_id, part.id, actor=self.actor, on=on)
        self._invoice(number + 1, on)

    def _invoice(self, number: int, on: date) -> None:
        part = parts_of(self.company_id, self.quote_id)[number]
        wanted = InvoiceIn(part_id=part.id, amount_minor=part.amount_minor)
        send_invoice(self.company_id, wanted, self.actor, on=on)

    def _pays(self, number: int, on: date) -> None:
        part = parts_of(self.company_id, self.quote_id)[number]
        bill = bills_for(self.company_id, [part.id])[part.id]
        ledger.receive_payment(
            self.company_id,
            bill["bill_id"],
            bill["open_minor"],
            on=on,
            description=f"Payment: Invoice {part.invoice_number}",
            actor=self.actor,
        )


# --- As a task ----------------------------------------------------------------------------


def who_fills(company_id: uuid.UUID) -> Member | None:
    """The head of the company, if this is part of its job. That is so only in samples."""
    head = db.session.scalar(scoped(Member, company_id).where(Member.reports_to_id.is_(None)))
    spec = tasks.spec_doc(head) if head else None
    return head if spec and spec.task_type(FILL_RECORDS) else None


def can_fill(company_id: uuid.UUID) -> bool:
    settings = get_company(company_id).settings
    return SETTING not in settings and is_empty(company_id) and who_fills(company_id) is not None


def ask_to_fill(company_id: uuid.UUID, *, actor: Actor) -> tuple[tasks.Task, bool]:
    """The owner presses the button. However often: there is one such task per company."""
    with transaction():
        head = who_fills(company_id)
        if head is None:
            raise AppError(
                "Made-up records can only go into a sample company that you described.",
                code="cannot_fill",
                status=409,
            )
        if not can_fill(company_id) and get_company(company_id).settings.get(SETTING) is None:
            raise AppError("This company already has records.", code="not_empty", status=409)
        task, is_new = tasks.create_task(
            company_id,
            type=FILL_RECORDS,
            title=tasks.spec_doc(head).task_type(FILL_RECORDS).title,
            member=head,
            actor=actor,
            idempotency_key=FILL_RECORDS,
        )
        if task.status == "needs_help":
            task = tasks.try_again(company_id, task.id, actor=actor)
    return task, is_new


def run_fill(context: TaskContext) -> dict[str, Any]:
    """No model is asked. Afterwards everybody starts with their first work."""
    with transaction():
        filled = fill_company_with_records(
            context.company_id, actor=Actor(kind="member", id=str(context.member_id))
        )
        if filled:
            from app.services.talk import chat

            # The history of a sample never passes the dispatcher, so its chat is written here
            chat.lines_from_saved_events(context.company_id)
            start_first_day(context.company_id)
    return {
        "headline": "This company has made-up records now, and everybody starts to work.",
        "days": made_up_data()[0].days,
    }


def start_first_day(company_id: uuid.UUID) -> None:
    """What would otherwise start on its own day: reports first, then the brief about them."""
    team = scoped(Member, company_id).where(Member.kind == "ai", Member.status.in_(AT_WORK))
    for member in db.session.scalars(team.order_by(Member.sort_order.desc())):
        spec = tasks.spec_doc(member)
        for rule in spec.schedules if spec else []:
            tasks.create_task(
                company_id,
                type=rule.task_type,
                title=spec.task_type(rule.task_type).title,
                member=member,
                actor=Actor.system(),
                input={"because": FIRST_DAY},
                idempotency_key=f"first_day:{spec.role}.{rule.key}",
            )


FILL_RECORDS_KIND = TaskKind(key=FILL_RECORDS, run=run_fill)
