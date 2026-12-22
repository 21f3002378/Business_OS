"""What this company is, for the head of the team (S30-05).

Aditi used to know the date, the last messages and what she looked up, but not what the
company does. This is read only: the description the owner wrote, the kinds of business, the
departments and the team. No amount, no customer, no stock: those come from her looks.
"""

from __future__ import annotations

import uuid
from typing import Any

from app.core.hide import hide_contact_details
from app.core.scope import scoped
from app.extensions import db
from app.models.company import CompanyPlan
from app.models.org import Department, Member
from app.services.company.companies import get_company

LONGEST_DESCRIPTION = 1200


def profile_of(company_id: uuid.UUID) -> dict[str, Any]:
    """Empty parts are left out, so a company without a description says nothing about it."""
    company = get_company(company_id)
    business = company.settings.get("business") or {}
    departments = {
        each.id: each.name
        for each in db.session.scalars(
            scoped(Department, company_id).order_by(Department.sort_order, Department.name)
        )
    }
    team = [
        {
            "name": member.display_name,
            "job": member.title,
            "is": "AI employee" if member.kind == "ai" else "person",
            "department": departments.get(member.department_id) or "Leadership",
        }
        for member in db.session.scalars(
            scoped(Member, company_id)
            .where(Member.status != "retired")
            .order_by(Member.sort_order, Member.display_name)
        )
    ]
    found: dict[str, Any] = {
        "name": company.name,
        "what_it_does": _description(company_id),
        "kinds_of_business": [line["label"] for line in business.get("lines", [])],
        "goods_or_services": list(business.get("goods") or []),
        "departments": list(departments.values()),
        "team": team,
        "limits": [limit["title"] for limit in company.settings.get("limits", [])],
    }
    return {key: value for key, value in found.items() if value}


def _description(company_id: uuid.UUID) -> str:
    text = db.session.scalar(
        scoped(CompanyPlan, company_id).with_only_columns(CompanyPlan.description)
    )
    text = hide_contact_details(" ".join((text or "").split()))
    return text[:LONGEST_DESCRIPTION]


def as_text(profile: dict[str, Any]) -> str:
    """The profile as plain sentences, for what is written without an AI, and for the fact
    book: every number in it is the owner's own."""
    lines = []
    if profile.get("what_it_does"):
        lines.append(f"{profile.get('name', 'Your company')}: {profile['what_it_does']}")
    elif profile.get("name"):
        lines.append(f"{profile['name']}.")
    if profile.get("kinds_of_business"):
        lines.append("Kinds of business: " + ", ".join(profile["kinds_of_business"]) + ".")
    if profile.get("departments"):
        lines.append("Departments: " + ", ".join(profile["departments"]) + ".")
    if profile.get("team"):
        people = [f"{each['name']} ({each['job']})" for each in profile["team"]]
        lines.append("Team: " + ", ".join(people) + ".")
    return "\n".join(lines)
