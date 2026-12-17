"""Files the owner keeps in the app, and the text taken out of them (sprint 28, D145)."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import Computed, ForeignKey, Index, LargeBinary, String, Text, false
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import CompanyScoped, check_enum, sequence_column

FILE_KINDS = ("pdf", "txt", "md", "csv")


class CompanyFile(CompanyScoped, db.Model):
    __tablename__ = "company_files"

    seq: Mapped[int] = sequence_column()
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    kind: Mapped[str] = mapped_column(check_enum("file_kind", *FILE_KINDS), nullable=False)
    size: Mapped[int] = mapped_column(nullable=False)
    department_key: Mapped[str | None] = mapped_column(String(64))
    ai_may_read: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())
    # Read only for a download or the export
    content: Mapped[bytes] = mapped_column(LargeBinary, nullable=False, deferred=True)


class CompanyFilePiece(CompanyScoped, db.Model):
    __tablename__ = "company_file_pieces"
    __table_args__ = (Index("ix_company_file_pieces_words", "words", postgresql_using="gin"),)

    file_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("company_files.id", ondelete="CASCADE"), nullable=False, index=True
    )
    position: Mapped[int] = mapped_column(nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    words: Mapped[Any] = mapped_column(
        TSVECTOR, Computed("to_tsvector('simple', text)", persisted=True), deferred=True
    )
