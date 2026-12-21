"""The org chart of one company."""

from flask import Blueprint, g
from flask_security import auth_required, current_user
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
from app.extensions import db
from app.models.org import Member
from app.services.company.companies import get_company
from app.services.company.org import get_org_graph
from app.services.company.templates import get_template
from app.services.talk import desk

bp = Blueprint("org", __name__)


def office_goods(company_id) -> str:
    company = get_company(company_id)
    chosen = (company.settings.get("looks") or {}).get("office_goods")
    return chosen or get_template(company.template_key).office_goods


def _member_out(member) -> OrgMemberOut:
    """A staff login gets "Open the desk" only where the desk opens for it (S29-07)."""
    out = OrgMemberOut.model_validate(member)
    if g.company_role != "owner":
        found = db.session.get(Member, member.id)
        out.may_open_desk = bool(
            found and desk.may_open(g.company_id, current_user.id, g.company_role, found)
        )
    return out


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
        members=[_member_out(m) for m in graph.members],
        former=[FormerMemberOut.model_validate(m) for m in graph.former],
        edges=[OrgEdgeOut(**edge) for edge in graph.edges],
        lines=graph.lines,
        office_goods=office_goods(g.company_id),
        limits=[OrgLimitOut(**limit) for limit in graph.limits],
        processes=[ProcessPlanOut.model_validate(plan) for plan in graph.processes],
    )
