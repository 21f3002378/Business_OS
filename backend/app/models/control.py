"""The owner's control: rules for what employees may do, and requests that wait for a decision."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import CompanyScoped, check_enum, jsonb_column

APPROVAL_STATUSES = (
    "pending",
    "approved",
    "rejected",
    "changed",  # the owner wants something else; a new request follows
    "outdated",  # the records changed before the owner approved
    "expired",
    "withdrawn",  # a rule forbids it now, or its task was dismissed
    "by_rule",  # done without asking, because a rule of the owner allows it
)
# Done quietly, done and told to the owner, asked first, or never done
RULES = ("allow", "report", "ask", "refuse")
APPLIES_TO = ("all", "role", "member")


class Approval(CompanyScoped, db.Model):
    """One exact action and what was decided about it.

    The action is never edited: a change makes a new row (decision D39).
    """

    __tablename__ = "approvals"
    __table_args__ = (
        UniqueConstraint("task_id", "round"),
        Index("ix_approvals_company_id_status", "company_id", "status"),
    )

    task_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tasks.id"), nullable=False)
    requested_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("members.id"), nullable=False)
    # 1, then 2 after a change
    round: Mapped[int] = mapped_column(nullable=False)
    # {"tool": name, "arguments": {...}}, carried out exactly like this
    action: Mapped[dict[str, Any]] = jsonb_column()
    summary: Mapped[str] = mapped_column(String(500), nullable=False)
    amount_minor: Mapped[int | None] = mapped_column(BigInteger)
    # What the owner sees next to the summary: lines, cash left, warnings
    card: Mapped[dict[str, Any]] = jsonb_column()
    status: Mapped[str] = mapped_column(
        check_enum("approval_status", *APPROVAL_STATUSES), nullable=False, default="pending"
    )
    # The user's id. Only a person can decide
    decided_by: Mapped[str | None] = mapped_column(String(64))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # The owner's words, or why it was closed
    reason: Mapped[str | None] = mapped_column(String(500))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # What carrying it out produced
    outcome: Mapped[dict[str, Any] | None] = jsonb_column(nullable=True)
    # Done without asking: "allow" or "report", as the owner's rule was at that moment
    rule: Mapped[str | None] = mapped_column(String(16))
    # When the owner saw what was done and told (rule "report")
    seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Policy(CompanyScoped, db.Model):
    """What happens when an employee wants to use a tool that changes something."""

    __tablename__ = "policies"
    __table_args__ = (UniqueConstraint("company_id", "tool_key", "applies_to", "target"),)

    tool_key: Mapped[str] = mapped_column(String(64), nullable=False)
    applies_to: Mapped[str] = mapped_column(check_enum("policy_applies_to", *APPLIES_TO))
    # A role key or a member id; empty for everyone
    target: Mapped[str] = mapped_column(String(64), nullable=False, default="", server_default="")
    rule: Mapped[str] = mapped_column(check_enum("policy_rule", *RULES))
    # Above a limit the owner is asked, whatever the rule says
    limit_amount_minor: Mapped[int | None] = mapped_column(BigInteger)
    # The most this employee may do in a day by this rule, all of it together
    limit_day_minor: Mapped[int | None] = mapped_column(BigInteger)
    # Item id to the most of it in one go, as text: {"...": "1000"}
    limit_quantities: Mapped[dict[str, Any]] = jsonb_column()
