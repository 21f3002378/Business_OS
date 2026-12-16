"""The talk of one owner with the head of one company, and what the head should remember."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import CompanyScoped, check_enum, jsonb_column, sequence_column

SPEAKERS = ("owner", "head")


class TalkMessage(CompanyScoped, db.Model):
    """One message. It is private and no business record, so it can really be deleted."""

    __tablename__ = "talk_messages"
    __table_args__ = (
        UniqueConstraint("company_id", "user_id", "request_id"),
        Index("ix_talk_messages_company_id_user_id_seq", "company_id", "user_id", "seq"),
    )

    seq: Mapped[int] = sequence_column()
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False)
    by: Mapped[str] = mapped_column(check_enum("talk_by", *SPEAKERS))
    text: Mapped[str] = mapped_column(Text, nullable=False)
    # What was looked at, where to check it, what can be started, what is not known
    details: Mapped[dict[str, Any]] = jsonb_column()
    task_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("tasks.id"), index=True)
    # Makes a message that arrives twice one message
    request_id: Mapped[str | None] = mapped_column(String(64))
    # Who the owner talks to. None: the head of the company, as before (S18-04)
    member_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("members.id"), index=True)


class TalkNote(CompanyScoped, db.Model):
    """Something the owner saved for the head to remember."""

    __tablename__ = "talk_notes"

    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False, index=True)
    text: Mapped[str] = mapped_column(String(300), nullable=False)
