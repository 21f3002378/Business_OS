"""Money in, out, held, owed and promised (read-only, D23). For the owner only (D29)."""

from flask import Blueprint, g, request
from flask_security import auth_required
from spectree import Response

from app.api.schemas import (
    ContactBalanceOut,
    ErrorOut,
    LedgerEntryOut,
    LedgerListIn,
    LedgerListOut,
    LedgerSummaryOut,
)
from app.api.spec import spec
from app.core.scope import company_access
from app.services import ledger
from app.services.companies import get_company
from app.services.contacts import contact_names

bp = Blueprint("ledger", __name__)
BASE = "/companies/<uuid:company_id>/ledger"
TAGS = ["Ledger"]


@bp.get(BASE)
@auth_required()
@company_access(role="owner")
@spec.validate(
    query=LedgerListIn,
    resp=Response(HTTP_200=LedgerListOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut),
    tags=TAGS,
)
def list_entries(company_id):
    """Ledger entries, newest first."""
    query: LedgerListIn = request.context.query
    page = ledger.list_entries(
        g.company_id,
        kind=query.kind,
        contact_id=query.contact_id,
        cursor=query.cursor,
        limit=query.limit,
    )
    names = contact_names(g.company_id, {entry.contact_id for entry in page.items})
    return LedgerListOut(
        entries=[
            LedgerEntryOut(
                id=entry.id,
                entry_date=entry.entry_date,
                kind=entry.kind,
                category=entry.category,
                amount_minor=entry.amount_minor,
                description=entry.description,
                contact_name=names.get(entry.contact_id),
                reference=entry.attributes.get("reference"),
                status=entry.status,
            )
            for entry in page.items
        ],
        next_cursor=page.next_cursor,
    )


@bp.get(f"{BASE}/summary")
@auth_required()
@company_access(role="owner")
@spec.validate(
    resp=Response(HTTP_200=LedgerSummaryOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut), tags=TAGS
)
def summary(company_id):
    """The four totals and who owes money, all calculated from the entries."""
    totals = ledger.totals(g.company_id)
    return LedgerSummaryOut(
        currency=get_company(g.company_id).currency,
        cash_minor=totals.cash_minor,
        held_minor=totals.held_minor,
        yours_minor=totals.yours_minor,
        owed_to_you_minor=totals.owed_to_you_minor,
        promised_minor=totals.promised_minor,
        customers=[
            ContactBalanceOut(
                contact_id=balance.contact_id,
                name=balance.name,
                owed_to_you_minor=balance.owed_to_you_minor,
            )
            for balance in ledger.customer_balances(g.company_id)
        ],
    )
