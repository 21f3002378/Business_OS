"""AI employees: their versioned job descriptions (design-v3 section 5)."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import CompanyScoped, check_enum, jsonb_column

SPEC_STATUSES = ("draft", "probation", "active", "retired")


class EmployeeSpec(CompanyScoped, db.Model):
    """One version of what an AI employee does, may use and may spend. Never edited."""

    __tablename__ = "employee_specs"
    __table_args__ = (UniqueConstraint("member_id", "version"),)

    member_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("members.id", name="fk_employee_specs_member_id_members"), nullable=False
    )
    version: Mapped[int] = mapped_column(nullable=False)
    spec: Mapped[dict[str, Any]] = jsonb_column()
    status: Mapped[str] = mapped_column(check_enum("employee_spec_status", *SPEC_STATUSES))
    # Where it came from, for example "role:inventory_manager:1"
    created_by: Mapped[str] = mapped_column(String(100), nullable=False)
    # What the practice run before hiring found, and how the probation ended (design-v3 section 9).
    # Empty for employees that came with the company
    probation_report: Mapped[dict[str, Any] | None] = jsonb_column(nullable=True)
