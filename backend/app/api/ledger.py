"""Money in, out, held, owed and promised (read-only, D23). For the owner only (D29)."""

from flask import Blueprint, g, request
from flask_security import auth_required, current_user
from spectree import Response

from app.api.schemas import (
    ContactBalanceOut,
    ErrorOut,
    LedgerEntryOut,
    LedgerListIn,
    LedgerListOut,
    LedgerSummaryOut,
    MoneyCameInIn,
    MoneyWayOut,
    MoneyWaysOut,
    OpenBillListOut,
    OpenBillOut,
)
from app.api.spec import spec
from app.core.history import Actor
from app.core.scope import company_access
from app.models.ledger import LedgerEntry
from app.services.company.companies import get_company, today_in
from app.services.records import ledger, receivables
from app.services.records.contacts import contact_names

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
    return LedgerListOut(entries=_entries(page.items), next_cursor=page.next_cursor)


def _entries(entries: list[LedgerEntry]) -> list[LedgerEntryOut]:
    names = contact_names(g.company_id, {entry.contact_id for entry in entries})
    return [
        LedgerEntryOut(
            id=entry.id,
            entry_date=entry.entry_date,
            kind=entry.kind,
            category=entry.category,
            amount_minor=entry.amount_minor,
            description=entry.description,
            contact_name=names.get(entry.contact_id),
            reference=entry.attributes.get("reference"),
            paid_by=entry.paid_by,
            status=entry.status,
        )
        for entry in entries
    ]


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


@bp.get(f"{BASE}/money-in-ways")
@auth_required()
@company_access(role="owner")
@spec.validate(
    resp=Response(HTTP_200=MoneyWaysOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut), tags=TAGS
)
def money_in_ways(company_id):
    """The money that came in this month, for each way it came, calculated from the entries."""
    company = get_company(g.company_id)
    today = today_in(company)
    found = ledger.money_in_by_way(g.company_id, today.replace(day=1), today)
    return MoneyWaysOut(
        currency=company.currency,
        month_start=today.replace(day=1),
        ways=[MoneyWayOut(paid_by=way, amount_minor=found[way]) for way in sorted(found, key=str)],
        total_minor=sum(found.values()),
    )


@bp.get(f"{BASE}/open-bills")
@auth_required()
@company_access(role="owner")
@spec.validate(
    resp=Response(HTTP_200=OpenBillListOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut), tags=TAGS
)
def open_bills(company_id):
    """What customers still have to pay, bill by bill, the oldest date to pay first."""
    company = get_company(g.company_id)
    return OpenBillListOut(
        currency=company.currency,
        bills=[
            OpenBillOut(
                id=each.bill.id,
                contact_name=each.name,
                reference=each.bill.reference,
                description=each.bill.description,
                entry_date=each.bill.entry_date,
                amount_minor=each.bill.amount_minor,
                open_minor=each.bill.open_minor,
                pay_by=each.pay_by,
                is_late=each.is_late,
            )
            for each in receivables.open_bills(company)
        ],
    )


@bp.post(f"{BASE}/open-bills/<uuid:bill_id>/payments")
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=MoneyCameInIn,
    resp=Response(
        HTTP_201=LedgerEntryOut,
        HTTP_403=ErrorOut,
        HTTP_404=ErrorOut,
        HTTP_409=ErrorOut,
        HTTP_422=ErrorOut,
    ),
    tags=TAGS,
)
def money_came_in(company_id, bill_id):
    """The owner saw that a customer paid, all or a part of it. The same ``request_id``
    counts once."""
    body: MoneyCameInIn = request.context.json
    entry = receivables.money_came_in(
        g.company_id,
        bill_id,
        body.amount_minor,
        on=body.on,
        request_id=body.request_id,
        paid_by=body.paid_by,
        actor=Actor.for_user(current_user),
    )
    return _entries([entry])[0], 201
