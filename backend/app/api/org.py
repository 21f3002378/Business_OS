"""The org chart of one company."""

from flask import Blueprint, g
from flask_security import auth_required
from spectree import Response

from app.api.schemas import (
    ErrorOut,
    FormerMemberOut,
    OrgDepartmentOut,
    OrgEdgeOut,
    OrgGraphOut,
    OrgLimitOut,
    OrgMemberOut,
    ProcessPlanOut,
)
from app.api.spec import spec
from app.core.scope import company_access
from app.services.companies import get_company
from app.services.org import get_org_graph
from app.services.templates import get_template

bp = Blueprint("org", __name__)


def office_goods(company_id) -> str:
    company = get_company(company_id)
    chosen = (company.settings.get("looks") or {}).get("office_goods")
    return chosen or get_template(company.template_key).office_goods


@bp.get("/companies/<uuid:company_id>/org/graph")
@auth_required()
@company_access(role="staff")
@spec.validate(resp=Response(HTTP_200=OrgGraphOut, HTTP_404=ErrorOut), tags=["Organization"])
def org_graph(company_id):
    """Departments, members (AI and human) and reporting lines."""
    graph = get_org_graph(g.company_id)
    return OrgGraphOut(
        company_id=graph.company_id,
        departments=[OrgDepartmentOut.model_validate(d) for d in graph.departments],
        members=[OrgMemberOut.model_validate(m) for m in graph.members],
        former=[FormerMemberOut.model_validate(m) for m in graph.former],
        edges=[OrgEdgeOut(**edge) for edge in graph.edges],
        lines=graph.lines,
        office_goods=office_goods(g.company_id),
        limits=[OrgLimitOut(**limit) for limit in graph.limits],
        processes=[ProcessPlanOut.model_validate(plan) for plan in graph.processes],
    )
