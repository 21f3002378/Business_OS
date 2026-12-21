"""A company's own forms (S31-01) and the results its owner called wrong (S31-07).

A form is data: a list of fields of a closed list of kinds (``app/engine/abilities/forms.py``). Each
change is a new row with the next version, so an order keeps the version it was read with."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import ForeignKey, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import CompanyScoped, jsonb_column, sequence_column


class CompanyForm(CompanyScoped, db.Model):
    __tablename__ = "forms"
    __table_args__ = (UniqueConstraint("company_id", "key", "version"),)

    seq: Mapped[int] = sequence_column()
    key: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    version: Mapped[int] = mapped_column(nullable=False, default=1, server_default="1")
    # The list of fields, as in a file of ``catalog/forms``
    fields: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    # The file it was copied from
    based_on: Mapped[str | None] = mapped_column(String(40))


class WrongResult(CompanyScoped, db.Model):
    """What an owner said was wrong in the work of an ability post. Names are hidden."""

    __tablename__ = "wrong_results"

    seq: Mapped[int] = sequence_column()
    task_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tasks.id"), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(80), nullable=False)
    work: Mapped[str] = mapped_column(String(120), nullable=False)
    given: Mapped[dict[str, Any]] = jsonb_column()
    result: Mapped[dict[str, Any]] = jsonb_column()
    words: Mapped[str] = mapped_column(Text, nullable=False)
    is_sample: Mapped[bool] = mapped_column(nullable=False, default=False, server_default="false")
