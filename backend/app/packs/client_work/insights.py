"""Key numbers of the pack."""

from __future__ import annotations

from sqlalchemy import exists, func, select

from app.core.key_numbers import KeyNumberValue
from app.extensions import db
from app.models.company import Company
from app.packs.client_work.models import Enquiry, JobPart, Quote


def open_enquiries(company: Company) -> KeyNumberValue:
    """Enquiries that nobody has quoted yet."""
    quoted = exists().where(Quote.enquiry_id == Enquiry.id)
    query = select(func.count()).where(Enquiry.company_id == company.id, ~quoted)
    return KeyNumberValue(db.session.scalar(query))


def running_jobs(company: Company) -> KeyNumberValue:
    """Accepted quotes with a part that is not done."""
    to_do = exists().where(JobPart.quote_id == Quote.id, JobPart.done_on.is_(None))
    query = select(func.count()).where(
        Quote.company_id == company.id, Quote.status == "accepted", to_do
    )
    return KeyNumberValue(db.session.scalar(query))
