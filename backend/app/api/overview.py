"""What the home screen shows about one company."""

from dataclasses import asdict

from flask import Blueprint, g, request
from flask_security import auth_required
from spectree import Response

from app.api.schemas import (
    AmountOut,
    BriefOut,
    BudgetLineOut,
    ErrorOut,
    InsightOut,
    InsightRowOut,
    InsightsOut,
    KeyNumberOut,
    OverviewOut,
    ReportIn,
    ReportOut,
    RunsOutOut,
)
from app.api.spec import spec
from app.core.periods import period_of
from app.core.scope import company_access
from app.services.company.companies import get_company, today_in
from app.services.talk.briefs import next_brief_at, todays_brief
from app.services.talk.insights import insights_of
from app.services.talk.overview import key_numbers, runs_out
from app.services.talk.period_report import period_report
from app.services.work import budgets, credits
from app.workforce.money_report import LABELS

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
    gone = runs_out(company) if is_owner else None
    budget = budgets.of(company.id) if is_owner and credits.is_on() else None
    return OverviewOut(
        budget=BudgetLineOut(monthly_credits=budget.monthly_credits, spent=budget.spent)
        if budget and budget.near
        else None,
        currency=company.currency,
        runs_out=RunsOutOut(**asdict(gone)) if gone else None,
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


@bp.get("/companies/<uuid:company_id>/insights")
@auth_required()
@company_access(role="owner")
@spec.validate(
    resp=Response(HTTP_200=InsightsOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut), tags=["Overview"]
)
def insights(company_id):
    """The numbers that fit this kind of business, compared with before."""
    company = get_company(g.company_id)
    return InsightsOut(
        currency=company.currency,
        insights=[
            InsightOut(
                key=found.insight.key,
                label=found.insight.label,
                unit=found.insight.unit,
                since=found.result.since,
                enough=found.result.enough,
                why_not=found.result.why_not,
                rows=[InsightRowOut(**asdict(row)) for row in found.result.rows],
            )
            for found in insights_of(company)
        ],
    )


@bp.get("/companies/<uuid:company_id>/report")
@auth_required()
@company_access(role="owner")
@spec.validate(
    query=ReportIn,
    resp=Response(HTTP_200=ReportOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut),
    tags=["Overview"],
)
def report(company_id):
    """What came in, what went out and what is left over, in a month or a quarter."""
    query: ReportIn = request.context.query
    company = get_company(g.company_id)
    start, end = period_of(today_in(company), query.kind, query.back)
    found = period_report(company, start, end)

    def amounts(by_category: dict[str, int]) -> list[AmountOut]:
        return [
            AmountOut(key=key, label=LABELS.get(key, key), amount_minor=minor)
            for key, minor in by_category.items()
        ]

    data = {name: getattr(found, name) for name in ReportOut.model_fields if hasattr(found, name)}
    return ReportOut(
        **data | {"earned": amounts(found.earned), "spent": amounts(found.spent)},
        kind=query.kind,
        back=query.back,
    )
