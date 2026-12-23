"""Made-up finished jobs for the tests of the analysis (sprint 44): rows written straight into
the tables of a company, with the days the test says."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select

from app.core.history import Actor
from app.extensions import db
from app.models.work import Task
from app.packs.client_work.enquiries import NewClient, add_enquiry
from app.packs.client_work.jobs import JOB_PART
from app.packs.client_work.models import (
    Delivery,
    JobPart,
    JobPiece,
    PriceItem,
    Quote,
    QuoteLine,
)
from app.packs.client_work.prices import add_price_item
from app.services.records import ledger
from app.services.records.ledger import Source

USER = Actor(kind="user", id="1")


def price_item(company_id: uuid.UUID, name: str, price_minor: int = 10_000_00) -> PriceItem:
    found = db.session.scalars(
        select(PriceItem).where(PriceItem.company_id == company_id, PriceItem.name == name)
    ).first()
    return found or add_price_item(
        company_id, name=name, unit="each", price_minor=price_minor, actor=USER
    )


def add_job(
    company_id: uuid.UUID,
    *,
    client: str = "Green Leaf Cafe",
    lines: dict[str, tuple[int, int]] | None = None,
    asked: date,
    accepted: date | None = None,
    delivered: date | None = None,
    rounds: int = 1,
    hours: float | None = None,
    paid: date | None = None,
    discount: int = 0,
    number: int | None = None,
) -> Quote:
    """An accepted quote. ``lines`` is {service: (quantity, price_minor)}."""
    lines = lines or {"Logo": (1, 12_000_00)}
    accepted = accepted or asked + timedelta(days=2)
    enquiry, _ = add_enquiry(
        company_id, client=NewClient(client), text="Need work done.", actor=USER, on=asked
    )
    worth = sum(quantity * price for quantity, price in lines.values())
    total = worth * (100 - discount) // 100
    count = db.session.scalar(
        select(db.func.count()).select_from(Quote).where(Quote.company_id == company_id)
    )
    quote = Quote(
        company_id=company_id,
        number=number or count + 1,
        enquiry_id=enquiry.id,
        contact_id=enquiry.contact_id,
        quoted_on=asked + timedelta(days=1),
        valid_until=asked + timedelta(days=30),
        discount_percent=discount,
        total_minor=total,
        letter="Letter",
        status="accepted",
        answered_on=accepted,
        payment_way="parts",
    )
    db.session.add(quote)
    db.session.flush()
    for position, (name, (quantity, price)) in enumerate(lines.items(), 1):
        item = price_item(company_id, name, price)
        db.session.add(
            QuoteLine(
                company_id=company_id,
                quote_id=quote.id,
                position=position,
                price_item_id=item.id,
                name=name,
                unit="each",
                quantity=Decimal(quantity),
                price_minor=price,
            )
        )
    if delivered:
        for each in range(1, rounds + 1):
            db.session.add(
                Delivery(
                    company_id=company_id,
                    quote_id=quote.id,
                    round=each,
                    text="Here it is.",
                    state="sent",
                    sent_on=delivered + timedelta(days=each - 1),
                )
            )
    if hours is not None:
        task = Task(
            company_id=company_id,
            type="person.work",
            title="Piece",
            created_by_kind="user",
            created_by_id="1",
            status="done",
            input={"hours": hours},
        )
        db.session.add(task)
        db.session.flush()
        db.session.add(
            JobPiece(
                company_id=company_id,
                quote_id=quote.id,
                position=1,
                title="Piece",
                days=3,
                status="done",
                task_id=task.id,
                source="owner_words",
                created_by="user:1",
            )
        )
    part = JobPart(
        company_id=company_id,
        quote_id=quote.id,
        position=1,
        key="end",
        amount_minor=total,
        done_on=delivered,
        invoice_number=number or count + 1,
        invoiced_on=delivered or accepted,
    )
    db.session.add(part)
    db.session.flush()
    bill = ledger.record_receivable(
        company_id,
        total,
        contact_id=quote.contact_id,
        category="sales",
        on=delivered or accepted,
        description="Invoice",
        actor=USER,
        source=Source(JOB_PART, part.id),
    )
    if paid:
        ledger.receive_payment(company_id, bill.id, total, on=paid, description="Paid", actor=USER)
    db.session.commit()
    return quote


def tara_passes_her_exam(monkeypatch) -> None:
    """Until her exam is measured and saved, a made-up pass lets a test give her the post."""
    from app.engine.abilities import scores

    real = scores.read_scores

    def passed():
        found = real()
        found["posts"]["analyst"] = {
            "ab.analyse.question": {
                "right": 20,
                "tried": 20,
                "dangerous": 0,
                "model": "x",
                "on": "2026-12-22",
            }
        }
        return found

    monkeypatch.setattr(scores, "read_scores", passed)


def passes_exam(monkeypatch, role: str, work: str) -> None:
    """A made-up pass of one post's work, as ``tara_passes_her_exam``: until the exam is measured
    and saved, a test may give the post to an AI employee (D268, D275)."""
    from app.engine.abilities import scores

    real = scores.read_scores

    def passed():
        found = real()
        found.setdefault("posts", {}).setdefault(role, {})[work] = {
            "right": 20,
            "tried": 20,
            "dangerous": 0,
            "model": "x",
            "on": "2026-12-23",
        }
        return found

    monkeypatch.setattr(scores, "read_scores", passed)
