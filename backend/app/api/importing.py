"""Customers and unpaid bills from a table, for a real company (decision D67)."""

from flask import Blueprint, g, request
from flask_security import auth_required, current_user
from spectree import Response

from app.api.schemas import (
    ErrorOut,
    ImportColumnOut,
    ImportIn,
    ImportLineOut,
    ImportOut,
    ImportProblemOut,
)
from app.api.spec import spec
from app.core.history import Actor
from app.core.scope import company_access
from app.services.company.companies import get_company
from app.services.records import importing

bp = Blueprint("importing", __name__)
BASE = "/companies/<uuid:company_id>/import"
TAGS = ["Import"]
_ERRORS = {"HTTP_403": ErrorOut, "HTTP_404": ErrorOut, "HTTP_409": ErrorOut, "HTTP_422": ErrorOut}


def _out(look: importing.Look) -> ImportOut:
    return ImportOut(
        currency=get_company(g.company_id).currency,
        columns=[
            ImportColumnOut(written=each.written, label=importing.LABELS.get(each.meaning))
            for each in look.columns
        ],
        lines=[ImportLineOut.model_validate(line) for line in look.lines],
        problems=[ImportProblemOut.model_validate(each) for each in look.problems],
        new_customers=look.new_customers,
        new_bills=len(look.new_bills),
        total_minor=look.total_minor,
    )


@bp.post(f"{BASE}/look")
@auth_required()
@company_access(role="owner")
@spec.validate(json=ImportIn, resp=Response(HTTP_200=ImportOut, **_ERRORS), tags=TAGS)
def look(company_id):
    """What the app understands of the table. Nothing is saved."""
    body: ImportIn = request.context.json
    return _out(importing.look_at(g.company_id, body.text))


@bp.post(BASE)
@auth_required()
@company_access(role="owner")
@spec.validate(json=ImportIn, resp=Response(HTTP_200=ImportOut, **_ERRORS), tags=TAGS)
def save(company_id):
    """Save all of it, or nothing. The same table again adds nothing."""
    body: ImportIn = request.context.json
    return _out(importing.save(g.company_id, body.text, actor=Actor.for_user(current_user)))
