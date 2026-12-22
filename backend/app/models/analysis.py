"""The analysis (sprint 44): what Tara answered, and the sheets the owner uploaded.

Both tables are never deleted from: an answer stays as it was said, a sheet is put away
(``archived``) and its rows stay (D260).
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import ForeignKey, Index, String, Text, false
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import CompanyScoped, check_enum, jsonb_column, sequence_column

ASKED_BY = ("owner", "schedule", "post")
RESULT_STATES = ("answered", "not_answerable", "needs_help")
SHEET_STATES = ("active", "archived")


class AnalysisResult(CompanyScoped, db.Model):
    """One question and its answer: the choice, the table, the chart, the sentences."""

    __tablename__ = "analysis_results"
    __table_args__ = (Index("ix_analysis_results_company_created", "company_id", "created_at"),)

    seq: Mapped[int] = sequence_column()
    question: Mapped[str] = mapped_column(Text, nullable=False)
    asked_by: Mapped[str] = mapped_column(check_enum("analysis_asked_by", *ASKED_BY))
    # The owner who asked (a user id), when the owner asked
    user_id: Mapped[int | None] = mapped_column(ForeignKey("user.id"))
    member_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("members.id"))
    task_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("tasks.id"), index=True)
    dataset: Mapped[str | None] = mapped_column(String(60))
    function: Mapped[str | None] = mapped_column(String(40))
    settings: Mapped[dict[str, Any]] = jsonb_column()
    state: Mapped[str] = mapped_column(check_enum("analysis_result_state", *RESULT_STATES))
    # Named so, to keep clear of SQLAlchemy's own "table" and "columns" words
    table_rows: Mapped[list[Any]] = mapped_column(JSONB, nullable=False, default=list)
    table_columns: Mapped[list[Any]] = mapped_column(JSONB, nullable=False, default=list)
    chart: Mapped[dict[str, Any]] = jsonb_column()
    facts: Mapped[list[Any]] = mapped_column(JSONB, nullable=False, default=list)
    sentences: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    # Code wrote the sentences, because the model's did not pass the number check
    plain: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())
    language: Mapped[str] = mapped_column(String(10), nullable=False, default="en")


class AnalysisSheet(CompanyScoped, db.Model):
    """A sheet the owner uploaded and saved: a dataset ``upload:<seq>``."""

    __tablename__ = "analysis_sheets"
    __table_args__ = (Index("ix_analysis_sheets_company_created", "company_id", "created_at"),)

    seq: Mapped[int] = sequence_column()
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    file_name: Mapped[str] = mapped_column(String(160), nullable=False)
    # [{"key", "label", "kind"}]
    columns: Mapped[list[Any]] = mapped_column(JSONB, nullable=False, default=list)
    # A list of rows, each a list of values in the column order
    rows: Mapped[list[Any]] = mapped_column(JSONB, nullable=False, default=list)
    row_count: Mapped[int] = mapped_column(nullable=False, default=0)
    state: Mapped[str] = mapped_column(
        check_enum("analysis_sheet_state", *SHEET_STATES), nullable=False, default="active"
    )
    user_id: Mapped[int | None] = mapped_column(ForeignKey("user.id"))
