"""The org chart: departments and members (AI employees and people)."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import ForeignKey, String, UniqueConstraint, false, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import CompanyScoped, check_enum

MEMBER_KINDS = ("ai", "human")
# How strong the AI of an employee is; none: the normal route of each kind of work (D112)
MODEL_LEVELS = ("light", "normal", "strong")
# AI lifecycle (design-v3 section 5) plus "invited" for people who have not joined yet
MEMBER_STATUSES = ("draft", "probation", "active", "paused", "retired", "invited")

# These do their work; everybody else skips their schedules
AT_WORK = ("probation", "active")


class Department(CompanyScoped, db.Model):
    __tablename__ = "departments"
    __table_args__ = (UniqueConstraint("company_id", "key"),)

    # Stable key from the template (decision D11), so workflows can refer to it
    key: Mapped[str | None] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("departments.id"), index=True)
    sort_order: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")


class Member(CompanyScoped, db.Model):
    """Anyone in the org: an AI employee or a person. Has at most one manager."""

    __tablename__ = "members"

    kind: Mapped[str] = mapped_column(check_enum("member_kind", *MEMBER_KINDS))
    # Role from the template, for example "inventory_manager" (decision D11)
    role_key: Mapped[str | None] = mapped_column(String(64), index=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("departments.id"), index=True
    )
    reports_to_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("members.id"), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("user.id"))
    # Someone the owner talks to: the head of the company, or marked in the template (D43)
    owner_contact: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=false()
    )
    # The active row of employee_specs. No foreign key: the two tables point at each other
    current_spec_id: Mapped[uuid.UUID | None] = mapped_column()
    status: Mapped[str] = mapped_column(
        check_enum("member_status", *MEMBER_STATUSES),
        nullable=False,
        default="active",
        server_default="active",
    )
    sort_order: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    model_level: Mapped[str | None] = mapped_column(check_enum("model_level", *MODEL_LEVELS))
    # Words for what a person can do ("web design"), at most eight (sprint 12)
    skills: Mapped[list[Any]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
