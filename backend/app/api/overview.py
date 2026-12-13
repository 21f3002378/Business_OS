"""What the home screen shows about one company."""

from dataclasses import asdict

from flask import Blueprint, g
from flask_security import auth_required
from spectree import Response

from app.api.schemas import BriefOut, ErrorOut, KeyNumberOut, OverviewOut
from app.api.spec import spec
from app.core.scope import company_access
from app.services.briefs import next_brief_at, todays_brief
from app.services.companies import get_company
from app.services.overview import key_numbers

bp = Blueprint("overview", __name__)


@bp.get("/companies/<uuid:company_id>/overview")
@auth_required()
@company_access(role="staff")
@spec.validate(resp=Response(HTTP_200=OverviewOut, HTTP_404=ErrorOut), tags=["Overview"])
def overview(company_id):
    """The key numbers this kind of business watches, calculated now, and the CEO's brief of
    this morning. Amounts and the brief: owner only."""
    company = get_company(g.company_id)
    is_owner = g.company_role == "owner"
    numbers = key_numbers(company, with_money=is_owner)
    brief = todays_brief(company) if is_owner else None
    return OverviewOut(
        currency=company.currency,
        key_numbers=[KeyNumberOut(**asdict(number)) for number in numbers],
        brief=BriefOut(
            task_id=brief.id,
            headline=brief.result["headline"],
            advice=brief.result["advice"],
            written_at=brief.updated_at,
        )
        if brief
        else None,
        next_brief_at=next_brief_at(company) if is_owner else None,
    )
