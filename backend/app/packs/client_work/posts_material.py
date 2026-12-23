"""Finished work that the social media team may post from (S46-04, D288).

A client's finished order is material only after the owner's switch **May be posted** (off by
default); an internal order is the company's own work and may be posted unless it is switched off,
except one asked for by a client's order, which follows that order's switch. What is given here
names no client, no contact and no amount: a title (never one with the client's name in it), the
kind of work, the day it was finished, the file or the delivery link.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable, Mapping
from datetime import date, timedelta

from sqlalchemy import select

from app.core.scope import scoped
from app.engine.packs import enabled_packs
from app.extensions import db
from app.models.contact import Contact
from app.packs.client_work.models import Delivery, Enquiry, Quote, QuoteLine
from app.packs.social.readers import MAY_POST, Material, details_of

# Where a clip order made by a talk remembers that talk (``video/clip_orders.ASKED_BY``), and the
# talk of a clip order that a plan of posts asked for (``CLIPS_OF``, S46-07)
ASKED_BY = "asked_by"
CLIPS_OF = "clips_of"


def _own_switch(enquiry: Enquiry) -> bool | None:
    said = (enquiry.attributes or {}).get(MAY_POST)
    return bool(said.get("value")) if isinstance(said, Mapping) else None


def may_post_of(company_id: uuid.UUID, ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, bool]:
    """Whether each order may be posted: its own switch, else client work off and our own work
    on; an internal order asked for by another order follows that order."""
    wanted = list(dict.fromkeys(ids))
    rows = {
        row.id: row
        for row in db.session.scalars(scoped(Enquiry, company_id).where(Enquiry.id.in_(wanted)))
    }
    found: dict[uuid.UUID, bool] = {}
    for key in wanted:
        row = rows.get(key)
        if row is None:
            found[key] = False
            continue
        own = _own_switch(row)
        if own is not None:
            found[key] = own
            continue
        parent = (row.attributes or {}).get(CLIPS_OF) or (row.attributes or {}).get(ASKED_BY)
        if row.internal and parent:
            try:
                parent_id = uuid.UUID(str(parent))
            except ValueError:
                parent_id = None
            if parent_id is not None and parent_id != key:
                parent_row = db.session.scalar(
                    scoped(Enquiry, company_id).where(Enquiry.id == parent_id)
                )
                if parent_row is not None:
                    found[key] = bool(_own_switch(parent_row)) if not parent_row.internal else True
                    continue
        found[key] = bool(row.internal)
    return found


def without_name(text: str | None, names: list[str]) -> str:
    """A title that names the client is no title: code's words stand for it."""
    text = " ".join(str(text or "").split())
    folded = text.casefold()
    return "" if any(name and name in folded for name in names) else text


def contact_names(company_id: uuid.UUID, contact_ids: set[uuid.UUID]) -> dict[uuid.UUID, list[str]]:
    found: dict[uuid.UUID, list[str]] = {}
    for row in db.session.scalars(scoped(Contact, company_id).where(Contact.id.in_(contact_ids))):
        name = " ".join((row.name or "").split()).casefold()
        found[row.id] = [name, *(part for part in name.split() if len(part) > 3)]
    return found


def finished_work(company_id: uuid.UUID, today: date, days: Mapping[str, int]) -> list[Material]:
    """Orders the client said yes to in the last days, newest first, and the internal orders
    with a finished file; each once, with its switch."""
    since = today - timedelta(days=int(days.get("finished", 180)) - 1)
    packs = set(enabled_packs(company_id))
    delivered = db.session.execute(
        select(Quote.enquiry_id, Quote.id, Delivery.answered_on, Delivery.link)
        .join(Quote, Quote.id == Delivery.quote_id)
        .where(
            Delivery.company_id == company_id,
            Delivery.state == "ok",
            Delivery.answered_on >= since,
        )
        .order_by(Delivery.answered_on.desc(), Delivery.seq.desc())
    ).all()
    newest: dict[uuid.UUID, tuple[uuid.UUID, date, str]] = {}
    for enquiry_id, quote_id, answered_on, link in delivered:
        newest.setdefault(enquiry_id, (quote_id, answered_on, link))
    internal = list(
        db.session.scalars(
            scoped(Enquiry, company_id)
            .where(Enquiry.internal.is_(True), Enquiry.received_on >= since)
            .order_by(Enquiry.received_on.desc(), Enquiry.seq.desc())
        )
    )
    enquiries = {
        row.id: row
        for row in db.session.scalars(
            scoped(Enquiry, company_id).where(Enquiry.id.in_(list(newest) or [uuid.uuid4()]))
        )
    }
    enquiries |= {row.id: row for row in internal}
    names = contact_names(company_id, {row.contact_id for row in enquiries.values()})
    lines = {
        quote_id: name
        for quote_id, name in db.session.execute(
            select(QuoteLine.quote_id, QuoteLine.name)
            .where(
                QuoteLine.company_id == company_id,
                QuoteLine.quote_id.in_([each[0] for each in newest.values()] or [uuid.uuid4()]),
            )
            .order_by(QuoteLine.quote_id, QuoteLine.position.desc())
        )
    }
    switches = may_post_of(company_id, [*newest, *(row.id for row in internal)])
    found: list[Material] = []
    for enquiry_id, (quote_id, answered_on, link) in newest.items():
        row = enquiries.get(enquiry_id)
        if row is None or row.internal:
            continue
        more = details_of(company_id, enquiry_id, packs)
        if more.get("skip"):
            continue
        hide = names.get(row.contact_id, [])
        files = [str(each) for each in more.get("file_ids") or []]
        found.append(
            Material(
                type="order",
                id=str(enquiry_id),
                kind=str(more.get("kind") or "video"),
                title=without_name(more.get("title"), hide),
                label=without_name(more.get("label") or lines.get(quote_id), hide),
                shape=more.get("shape"),
                seconds=more.get("seconds"),
                finished_on=answered_on,
                file_ids=files,
                link=None if files else (link or None),
                can_give_clips=bool(more.get("can_give_clips")),
                client_work=True,
                may_post=switches.get(enquiry_id, False),
            )
        )
    for row in internal:
        more = details_of(company_id, row.id, packs)
        files = [str(each) for each in more.get("file_ids") or []]
        if more.get("skip") or not files:
            continue
        found.append(
            Material(
                type="order",
                id=str(row.id),
                kind=str(more.get("kind") or "video"),
                title=without_name(more.get("title") or row.text, []),
                label=str(more.get("label") or ""),
                shape=more.get("shape"),
                seconds=more.get("seconds"),
                finished_on=row.received_on,
                file_ids=files,
                can_give_clips=bool(more.get("can_give_clips")),
                client_work=False,
                may_post=switches.get(row.id, True),
            )
        )
    return found


def order_exists(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> Enquiry | None:
    return db.session.scalar(scoped(Enquiry, company_id).where(Enquiry.id == enquiry_id))
