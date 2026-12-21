"""Asking after a quote that nobody answered (S20-07).

After some days without an answer (7 by default, the setting ``follow_up_after_days`` of the
quote's playbook) the owner gets a text to send with WhatsApp, once. The app sends nothing
(D103). Quotes that were answered or replaced get none.
"""

from __future__ import annotations

import uuid
from datetime import date, timedelta

from sqlalchemy import select

from app.core.fact_check import spoken_date
from app.core.history import Actor
from app.core.money import format_money
from app.core.scope import scoped
from app.core.transaction import transaction
from app.extensions import db
from app.models.company import Company
from app.models.work import Playbook
from app.packs.client_work.history import note
from app.packs.client_work.models import Quote
from app.packs.client_work.quotes import QUOTE
from app.services.records.contacts import get_contact

DEFAULT_DAYS = 7
SETTING = "follow_up_after_days"
PLAYBOOK = "quote"


def days_of(company_id: uuid.UUID) -> int:
    found = db.session.scalar(
        select(Playbook).where(Playbook.company_id == company_id, Playbook.key == PLAYBOOK)
    )
    settings = (found.definition if found else {}).get("settings", {})
    days = settings.get(SETTING, DEFAULT_DAYS)
    return days if isinstance(days, int) and days > 0 else DEFAULT_DAYS


def ask_after_quotes(company_id: uuid.UUID, today: date) -> int:
    """Mark the quotes that need a word from the owner. Returns how many are new."""
    latest = today - timedelta(days=days_of(company_id))
    due = db.session.scalars(
        scoped(Quote, company_id).where(
            Quote.status == "sent", Quote.followed_up_on.is_(None), Quote.quoted_on <= latest
        )
    ).all()
    for quote in due:
        with transaction():
            quote.followed_up_on = today
            note(company_id, "cw.quote_follow_up", QUOTE, quote.id, Actor.system(), {"on": today})
    return len(due)


def text_for(company: Company, quote: Quote) -> str:
    """What the owner may send. Only the number and the dates of the quote stand in it."""
    client = get_contact(company.id, quote.contact_id)
    return (
        f"Hello {client.name}, a few days ago I sent you quote {quote.number} "
        f"({format_money(quote.total_minor, company.currency)}). "
        f"It is valid until {spoken_date(quote.valid_until)} {quote.valid_until.year}. "
        "Do you have any question, or shall we start? Thank you."
    )


__all__ = ["ask_after_quotes", "text_for"]
