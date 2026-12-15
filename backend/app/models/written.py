"""What the owner wrote down in a sentence or a short form (sprint 11).

One row for each thing in a tap. The records themselves (ledger entries, orders, stock
movements) stay where they are; ``refs`` says which ones this row made, so that it can be undone.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import Date, DateTime, ForeignKey, Index, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import CompanyScoped, jsonb_column, sequence_column


class WrittenDown(CompanyScoped, db.Model):
    __tablename__ = "written_down"
    __table_args__ = (
        # Pressing twice, or two taps at the same moment, is one tap
        UniqueConstraint("company_id", "group_id", "position"),
        Index("ix_written_down_company_id_seq", "company_id", "seq"),
    )

    seq: Mapped[int] = sequence_column()
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False)
    # From the page, one for each tap; the things of one sentence share it
    group_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    position: Mapped[int] = mapped_column(nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    happened_on: Mapped[date] = mapped_column(Date, nullable=False)
    # The words of the owner, when there were some
    sentence: Mapped[str | None] = mapped_column(Text)
    # What was understood and saved, as the card showed it
    data: Mapped[dict[str, Any]] = jsonb_column()
    # What it made: [{"type": "ledger_entry", "id": "..."}]
    refs: Mapped[list[dict[str, str]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    undone_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    undone_because: Mapped[str | None] = mapped_column(String(200))
    undone_by: Mapped[int | None] = mapped_column(ForeignKey("user.id"))
