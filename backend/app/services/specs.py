"""Job descriptions of AI employees: the role files, and giving one to a member.

A role is configuration (``roles_data/*.json``), never code. It is copied into a company
when the company is created, so a later change of the file never alters an employee that
already works (design-v3 sections 3 and 5).
"""

from __future__ import annotations

import uuid

from app.core.employee_spec import EmployeeSpecDoc
from app.core.history import Actor, audit, emit_event
from app.core.transaction import transaction
from app.extensions import db
from app.models.company import Company
from app.models.org import Member
from app.models.workforce import EmployeeSpec
from app.services.triggers import install_triggers


def install_spec(
    company: Company, member: Member, spec: EmployeeSpecDoc, *, actor: Actor, data_origin: str
) -> EmployeeSpec:
    """Give a member its first job description, with its schedules and event rules."""
    with transaction():
        row = EmployeeSpec(
            id=uuid.uuid4(),
            company_id=company.id,
            member_id=member.id,
            version=1,
            spec=spec.model_dump(mode="json"),
            status="active",
            created_by=f"role:{spec.role}:{spec.version}",
            data_origin=data_origin,
        )
        db.session.add(row)
        db.session.flush()
        member.current_spec_id = row.id
        install_triggers(company, member.id, spec, data_origin=data_origin)
        details = {"member_id": member.id, "role": spec.role, "version": row.version}
        audit(
            company.id,
            "employee.spec_installed",
            actor=actor,
            target_type="member",
            target_id=member.id,
            details=details,
        )
        emit_event(company.id, "employee.spec_installed", details)
    return row
