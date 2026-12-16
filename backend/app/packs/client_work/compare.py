"""How quotes turn into work, and what is still to be billed (S10-05)."""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import func, select

from app.core.insights import Insight, InsightResult, Row, too_little
from app.core.scope import scoped
from app.extensions import db
from app.models.company import Company
from app.models.contact import Contact
from app.packs.client_work.models import JobPart, Quote

WINDOW = 90
# Fewer answers than this say nothing about how often a quote is accepted
ENOUGH_ANSWERS = 5
MOST_ROWS = 5


def quotes_won(company: Company, today: date) -> InsightResult:
    start = today - timedelta(days=WINDOW - 1)

    def answers(first: date, last: date) -> dict[str, int]:
        rows = db.session.execute(
            select(Quote.status, func.count())
            .where(
                Quote.company_id == company.id,
                Quote.status.in_(("accepted", "declined")),
                Quote.answered_on.between(first, last),
            )
            .group_by(Quote.status)
        )
        return dict(rows.all())

    now = answers(start, today)
    answered = sum(now.values())
    if answered < ENOUGH_ANSWERS:
        words = "1 answer" if answered == 1 else f"{answered} answers"
        return too_little(f"Only {words} from clients in {WINDOW} days. Too little to say.", start)
    first = db.session.scalar(
        select(func.min(Quote.quoted_on)).where(Quote.company_id == company.id)
    )
    before_start = start - timedelta(days=WINDOW)
    before = None
    if first and first <= before_start:
        before = answers(before_start, start - timedelta(days=1)).get("accepted", 0)
    won = now.get("accepted", 0)
    return InsightResult((Row("Quotes won", won, before, f"of {answered} answered"),), since=start)


def open_jobs(company: Company, today: date) -> InsightResult:
    """Accepted work that is not finished, with what can still be billed."""
    jobs = db.session.execute(
        select(Quote, Contact.name)
        .join(Contact, Contact.id == Quote.contact_id)
        .where(
            Quote.company_id == company.id,
            Contact.company_id == company.id,
            Quote.status == "accepted",
        )
        .order_by(Quote.answered_on, Quote.number)
    ).all()
    parts: dict = {}
    for part in db.session.scalars(
        scoped(JobPart, company.id).where(JobPart.quote_id.in_([quote.id for quote, _ in jobs]))
    ):
        parts.setdefault(part.quote_id, []).append(part)
    rows = []
    for quote, client in jobs:
        of_job = parts.get(quote.id, [])
        unfinished = any(part.done_on is None for part in of_job)
        unbilled = sum(part.amount_minor for part in of_job if part.invoice_number is None)
        if unfinished:
            rows.append(Row(f"Quote {quote.number}, {client}", unbilled, note="still to bill"))
    if not rows:
        return too_little("No job is open right now.")
    return InsightResult(tuple(rows[:MOST_ROWS]))


def waiting_quotes(company: Company, today: date) -> InsightResult:
    """Quotes sent and still valid, the oldest first. The note is the day it was sent."""
    found = db.session.scalars(
        scoped(Quote, company.id)
        .where(Quote.status == "sent", Quote.valid_until >= today)
        .order_by(Quote.created_at)
    ).all()
    return InsightResult(
        tuple(
            Row(
                f"Quote {quote.number}", quote.total_minor, note=quote.created_at.date().isoformat()
            )
            for quote in found
        )
    )


INSIGHTS = (
    Insight("waiting_quotes", "Quotes waiting for a yes", "money", waiting_quotes),
    Insight("quotes_won", "Quotes won, last 90 days", "count", quotes_won),
    Insight("open_jobs", "Open jobs", "money", open_jobs),
)
