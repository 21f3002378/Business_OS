"""Lists the owner asked for and approved (sprint 27): a definition, and rows checked against it.

The definition is data from closed lists of choices. No AI writes code, and no AI writes rows.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import CompanyScoped, jsonb_column, sequence_column


class CustomList(CompanyScoped, db.Model):
    __tablename__ = "custom_lists"

    seq: Mapped[int] = sequence_column()
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    # purpose, fields, title_field, reminder, see, change (services/list_check.py)
    definition: Mapped[dict[str, Any]] = jsonb_column()
    version: Mapped[int] = mapped_column(nullable=False, default=1, server_default="1")
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CustomRow(CompanyScoped, db.Model):
    __tablename__ = "custom_rows"

    seq: Mapped[int] = sequence_column()
    list_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("custom_lists.id"), nullable=False, index=True
    )
    data: Mapped[dict[str, Any]] = jsonb_column()
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
