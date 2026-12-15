"""One import of goods, stock, sellers or prices, so that it can be taken back (S15-06)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import CompanyScoped, check_enum, jsonb_column

IMPORT_KINDS = ("goods", "stock", "sellers", "prices")
IMPORT_STATUSES = ("saved", "undone")


class ImportBatch(CompanyScoped, db.Model):
    """What one import made. The rows themselves are never removed: undo archives them or
    writes the opposite stock movement."""

    __tablename__ = "import_batches"
    __table_args__ = (Index("ix_import_batches_company_id_created_at", "company_id", "created_at"),)

    kind: Mapped[str] = mapped_column(check_enum("import_kind", *IMPORT_KINDS))
    status: Mapped[str] = mapped_column(
        check_enum("import_status", *IMPORT_STATUSES),
        nullable=False,
        default="saved",
        server_default="saved",
    )
    # Ids of what was made, and the prices before: {"items": [...], "contacts": [...], ...}
    made: Mapped[dict[str, Any]] = jsonb_column()
    # A short line for the page: "12 goods"
    summary: Mapped[str] = mapped_column(String(120), nullable=False, default="")
