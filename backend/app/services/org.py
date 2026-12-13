"""The org graph for the Company View: departments, members and reporting lines."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.core.scope import scoped
from app.extensions import db
from app.models.org import Department, Member


@dataclass(frozen=True)
class OrgGraph:
    company_id: uuid.UUID
    departments: list[Department]
    members: list[Member]
    # Who was let go: not in the team, but their name stands on the work they did
    former: list[Member]
    edges: list[dict]


def get_org_graph(company_id: uuid.UUID) -> OrgGraph:
    """Everything needed to draw the org chart. Retired members stand apart.

    Live status (working, waiting...) joins this graph in sprint 6.
    """
    departments = db.session.scalars(
        scoped(Department, company_id).order_by(Department.sort_order, Department.name)
    ).all()
    everybody = db.session.scalars(
        scoped(Member, company_id).order_by(Member.sort_order, Member.display_name)
    ).all()
    members = [member for member in everybody if member.status != "retired"]
    present = {member.id for member in members}
    edges = [
        {"source": member.reports_to_id, "target": member.id, "kind": "reports_to"}
        for member in members
        if member.reports_to_id in present
    ]
    return OrgGraph(
        company_id=company_id,
        departments=list(departments),
        members=members,
        former=[member for member in everybody if member.status == "retired"],
        edges=edges,
    )
