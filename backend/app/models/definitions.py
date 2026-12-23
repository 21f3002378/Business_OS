"""The versions of a company's own definitions (sprint 47, S47-01, D300).

One row is one version of an owner's design of a post, or of the company's own workflow, step
list, checklist or text plan. A version is never edited and never deleted: a newer one makes the
older one ``retired``, and going back makes a new version with the old body (D303). Built-in
definitions stay files until the company first changes one; then the file's body is kept as the
first row and the change is the next one.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import Index, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import CompanyScoped, check_enum, jsonb_column, sequence_column

KINDS = ("post", "workflow", "steps", "checklist", "text")
STATES = ("draft", "probation", "active", "retired")


class Definition(CompanyScoped, db.Model):
    __tablename__ = "definitions"
    __table_args__ = (
        UniqueConstraint("company_id", "kind", "key", "version"),
        Index("ix_definitions_company_created", "company_id", "created_at"),
        Index("ix_definitions_company_kind_key", "company_id", "kind", "key"),
    )

    seq: Mapped[int] = sequence_column()
    kind: Mapped[str] = mapped_column(check_enum("definition_kind", *KINDS))
    # "own_1" for an own post; the workflow's key; a list's key ("own_" + a slug for a new one)
    key: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[int] = mapped_column(nullable=False)
    # The document, checked by the kind's model before it was saved
    body: Mapped[dict[str, Any]] = jsonb_column()
    state: Mapped[str] = mapped_column(check_enum("definition_state", *STATES), nullable=False)
    # "file:quote:1" (the file it came from), "version:2" (gone back to), or none
    based_on: Mapped[str | None] = mapped_column(String(100))
    # Code's items of what changed against the version before (words in versions.json)
    change: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    # Posts: the result of the owner's examples, {right, tried, dangerous, on, model, lines}
    exam: Mapped[dict[str, Any] | None] = jsonb_column(nullable=True)
    # The user who made it (D249); none for the system
    made_by: Mapped[int | None] = mapped_column(nullable=True)
