"""What the client-work pack lets a question ask about: orders and jobs (sprint 44).

Plain reads of this company's rows. Nothing is written here.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import date

import pandas as pd
from sqlalchemy import select

from app.core.scope import scoped
from app.engine.tools.analysis.datasets import MOST_ROWS, Dataset
from app.extensions import db
from app.models.ledger import LedgerEntry
from app.models.work import Task
from app.packs.client_work.jobs import JOB_PART
from app.packs.client_work.models import (
    Delivery,
    Enquiry,
    JobPart,
    JobPiece,
    Quote,
    QuoteLine,
)
from app.services.records.contacts import contact_names

PACK = "client_work"


def _accepted(company_id: uuid.UUID) -> dict[uuid.UUID, Quote]:
    """The accepted quote of each enquiry (the newest when there are two)."""
    found: dict[uuid.UUID, Quote] = {}
    for quote in db.session.scalars(
        scoped(Quote, company_id).where(Quote.status == "accepted").order_by(Quote.number)
    ):
        found[quote.enquiry_id] = quote
    return found


def _first_sent(company_id: uuid.UUID) -> dict[uuid.UUID, date]:
    """The day the first delivery of each quote was sent."""
    sent: dict[uuid.UUID, date] = {}
    for each in db.session.scalars(
        scoped(Delivery, company_id).where(Delivery.sent_on.is_not(None))
    ):
        if each.quote_id not in sent or each.sent_on < sent[each.quote_id]:
            sent[each.quote_id] = each.sent_on
    return sent


def _paid_on(company_id: uuid.UUID, quote_ids: set[uuid.UUID]) -> dict[uuid.UUID, date]:
    """The day a quote was paid in full: its bills (receivables of its parts) are all settled by
    payments, and this is the day of the last payment. Not paid in full: no day."""
    parts = {
        each.id: each.quote_id
        for each in db.session.scalars(
            scoped(JobPart, company_id).where(JobPart.quote_id.in_(quote_ids))
        )
    }
    bills = {
        each.id: each
        for each in db.session.scalars(
            scoped(LedgerEntry, company_id).where(
                LedgerEntry.kind == "receivable",
                LedgerEntry.status == "posted",
                LedgerEntry.source_type == JOB_PART,
                LedgerEntry.source_id.in_(set(parts)),
            )
        )
    }
    owed: dict[uuid.UUID, int] = defaultdict(int)
    for bill in bills.values():
        owed[parts[bill.source_id]] += bill.amount_minor
    paid: dict[uuid.UUID, int] = defaultdict(int)
    last: dict[uuid.UUID, date] = {}
    for entry in db.session.scalars(
        scoped(LedgerEntry, company_id).where(
            LedgerEntry.kind == "income",
            LedgerEntry.status == "posted",
            LedgerEntry.settles_id.in_(set(bills)),
        )
    ):
        quote_id = parts[bills[entry.settles_id].source_id]
        paid[quote_id] += entry.amount_minor
        if quote_id not in last or entry.entry_date > last[quote_id]:
            last[quote_id] = entry.entry_date
    return {quote_id: last[quote_id] for quote_id, total in owed.items() if paid[quote_id] >= total}


def read_orders(company_id: uuid.UUID, first: date | None, last: date | None) -> pd.DataFrame:
    """One row an enquiry of a client, with the day it reached each stage."""
    query = scoped(Enquiry, company_id).where(Enquiry.internal.is_(False))
    if first:
        query = query.where(Enquiry.received_on >= first)
    if last:
        query = query.where(Enquiry.received_on <= last)
    enquiries = db.session.scalars(
        query.order_by(Enquiry.received_on, Enquiry.seq).limit(MOST_ROWS + 1)
    ).all()
    names = contact_names(company_id, {each.contact_id for each in enquiries})
    ids = {each.id for each in enquiries}
    quoted: dict[uuid.UUID, date] = {}
    for quote in db.session.scalars(scoped(Quote, company_id).where(Quote.enquiry_id.in_(ids))):
        if quote.enquiry_id not in quoted or quote.quoted_on < quoted[quote.enquiry_id]:
            quoted[quote.enquiry_id] = quote.quoted_on
    accepted = {key: value for key, value in _accepted(company_id).items() if key in ids}
    sent = _first_sent(company_id)
    paid = _paid_on(company_id, {each.id for each in accepted.values()})
    return pd.DataFrame(
        {
            "day": [each.received_on for each in enquiries],
            "client": [names.get(each.contact_id) for each in enquiries],
            "asked": [each.received_on for each in enquiries],
            "quoted": [quoted.get(each.id) for each in enquiries],
            "accepted": [
                accepted[each.id].answered_on if each.id in accepted else None for each in enquiries
            ],
            "delivered": [
                sent.get(accepted[each.id].id) if each.id in accepted else None
                for each in enquiries
            ],
            "paid": [
                paid.get(accepted[each.id].id) if each.id in accepted else None
                for each in enquiries
            ],
        }
    )


def _hours_of(company_id: uuid.UUID, quote_ids: set[uuid.UUID]) -> dict[uuid.UUID, float]:
    """The hours that people wrote when they handed in the pieces of each quote."""
    pieces = db.session.execute(
        select(JobPiece.quote_id, Task.input)
        .join(Task, Task.id == JobPiece.task_id)
        .where(JobPiece.company_id == company_id, JobPiece.quote_id.in_(quote_ids))
    ).all()
    hours: dict[uuid.UUID, float] = defaultdict(float)
    for quote_id, given in pieces:
        written = (given or {}).get("hours")
        if isinstance(written, int | float):
            hours[quote_id] += float(written)
    return dict(hours)


def read_jobs(company_id: uuid.UUID, first: date | None, last: date | None) -> pd.DataFrame:
    """One row a line of an accepted quote: what it earned, how long it took, how many rounds."""
    query = scoped(Quote, company_id).where(Quote.status == "accepted")
    if first:
        query = query.where(Quote.answered_on >= first)
    if last:
        query = query.where(Quote.answered_on <= last)
    quotes = db.session.scalars(query.order_by(Quote.answered_on, Quote.number)).all()
    ids = {each.id for each in quotes}
    lines: dict[uuid.UUID, list[QuoteLine]] = defaultdict(list)
    for line in db.session.scalars(
        scoped(QuoteLine, company_id)
        .where(QuoteLine.quote_id.in_(ids))
        .order_by(QuoteLine.position)
    ):
        lines[line.quote_id].append(line)
    names = contact_names(company_id, {each.contact_id for each in quotes})
    sent = _first_sent(company_id)
    rounds: dict[uuid.UUID, int] = {}
    for delivery in db.session.scalars(
        scoped(Delivery, company_id).where(
            Delivery.quote_id.in_(ids), Delivery.sent_on.is_not(None)
        )
    ):
        rounds[delivery.quote_id] = max(rounds.get(delivery.quote_id, 0), delivery.round)
    hours = _hours_of(company_id, ids)
    rows: list[dict] = []
    for quote in quotes:
        mine = lines.get(quote.id, [])
        worth = [int(line.quantity * line.price_minor) for line in mine]
        whole = sum(worth)
        for line, each in zip(mine, worth, strict=True):
            share = each / whole if whole else 0
            rows.append(
                {
                    "day": quote.answered_on,
                    "client": names.get(quote.contact_id),
                    "service": line.name,
                    "quantity": float(line.quantity),
                    # The line's share of what the client pays after the discount
                    "amount": round(quote.total_minor * share),
                    "days": (sent[quote.id] - quote.answered_on).days if quote.id in sent else None,
                    "rounds": rounds.get(quote.id),
                    "hours": hours[quote.id] * share if quote.id in hours else None,
                }
            )
    return pd.DataFrame(rows[: MOST_ROWS + 1])


DATASETS = (Dataset("orders", PACK, read_orders), Dataset("jobs", PACK, read_jobs))
