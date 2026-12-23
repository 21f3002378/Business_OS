"""The weekly look (sprint 45): the cards the CEO proposed to the owner (S45-05, D274).

A card is never deleted: the owner's press makes it ``done`` or ``not_now``, and a newer card of
the same target makes it ``outdated``. Only the owner's press changes the company (D81, D82).
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import Date, DateTime, ForeignKey, Index, String, false
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import CompanyScoped, check_enum, sequence_column

KINDS = ("add_team", "add_post", "switch_on", "switch_off", "change_setting")
STATES = ("open", "done", "not_now", "outdated")


class ManagementProposal(CompanyScoped, db.Model):
    """One card of the weekly look: its kind, its target, and code's words and reasons."""

    __tablename__ = "management_proposals"
    __table_args__ = (
        Index("ix_management_proposals_company_created", "company_id", "created_at"),
        Index("ix_management_proposals_company_state", "company_id", "state"),
    )

    seq: Mapped[int] = sequence_column()
    # The leader's task of the weekly look that made the card
    task_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("tasks.id"), index=True)
    # The Monday of the week looked at
    week_of: Mapped[date] = mapped_column(Date, nullable=False)
    kind: Mapped[str] = mapped_column(check_enum("management_proposal_kind", *KINDS, length=20))
    target: Mapped[str] = mapped_column(String(120), nullable=False)
    # {"before", "after"} for a setting
    value: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    # The cited fact sentences, copied, in code's words
    reasons: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    credits_a_month: Mapped[int | None] = mapped_column(nullable=True)
    # Code's own choice: the model's answer stayed wrong after the correction round
    by_code: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())
    state: Mapped[str] = mapped_column(
        check_enum("management_proposal_state", *STATES), nullable=False, default="open"
    )
    # The owner who answered (a user id, D249)
    decided_by: Mapped[int | None] = mapped_column(nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # What the press did
    outcome: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
