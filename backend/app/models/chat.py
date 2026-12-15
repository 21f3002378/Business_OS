"""The company chat (sprint 19): rooms, who is in a job room, messages, and what each login read.

Messages are business records: they are never deleted (the talk with Aditi is the exception,
D102). A line an AI employee posts is written by code from a saved record, never by a model.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import CompanyScoped, check_enum, jsonb_column, sequence_column

ROOM_KINDS = ("company", "department", "job")
MESSAGE_KINDS = ("text", "work", "card")
LONGEST_MESSAGE = 2000


class ChatRoom(CompanyScoped, db.Model):
    __tablename__ = "chat_rooms"
    __table_args__ = (UniqueConstraint("company_id", "key"),)

    # "company", "department:<id>" or "job:<quote id>": the same room is never made twice
    key: Mapped[str] = mapped_column(String(80), nullable=False)
    kind: Mapped[str] = mapped_column(check_enum("chat_room_kind", *ROOM_KINDS))
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    department_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("departments.id"))
    quote_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("cw_quotes.id"))
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ChatMember(CompanyScoped, db.Model):
    """A person in a job room (the other rooms follow the chart by rule)."""

    __tablename__ = "chat_members"
    __table_args__ = (UniqueConstraint("company_id", "room_id", "member_id"),)

    room_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("chat_rooms.id"), nullable=False)
    member_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("members.id"), nullable=False)


class ChatRead(CompanyScoped, db.Model):
    """How far one login has read one room."""

    __tablename__ = "chat_reads"
    __table_args__ = (UniqueConstraint("company_id", "room_id", "user_id"),)

    room_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("chat_rooms.id"), nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False)
    last_read_seq: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)


class ChatMessage(CompanyScoped, db.Model):
    __tablename__ = "chat_messages"
    __table_args__ = (
        UniqueConstraint("company_id", "dedupe_key"),
        Index("ix_chat_messages_room_id_seq", "room_id", "seq"),
    )

    room_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("chat_rooms.id"), nullable=False)
    seq: Mapped[int] = sequence_column()
    # The message this one answers under (a thread starts at the message that gave the work)
    thread_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("chat_messages.id"))
    by_member_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("members.id"))
    by_user_id: Mapped[int | None] = mapped_column(ForeignKey("user.id"))
    kind: Mapped[str] = mapped_column(check_enum("chat_message_kind", *MESSAGE_KINDS))
    text: Mapped[str] = mapped_column(Text, nullable=False)
    task_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("tasks.id"), index=True)
    approval_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("approvals.id"))
    # Only the owner reads it: lines about work that was not given in a chat (D109)
    owner_only: Mapped[bool] = mapped_column(nullable=False, default=False, server_default="false")
    # Makes the same line, from the same record, one line
    dedupe_key: Mapped[str | None] = mapped_column(String(160))
    details: Mapped[dict[str, Any]] = jsonb_column()
