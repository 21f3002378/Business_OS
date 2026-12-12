"""What happened: events (the outbox) and the audit log."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, DateTime, Identity, Index, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import ACTOR_KINDS, CompanyScoped, check_enum, jsonb_column


class Event(CompanyScoped, db.Model):
    """Written in the same transaction as the change it describes."""

    __tablename__ = "events"
    __table_args__ = (
        # Live stream replay: newer events of one company, in order
        Index("ix_events_company_id_seq", "company_id", "seq"),
        # The dispatcher reads only events it has not handled yet
        Index("ix_events_undispatched_seq", "seq", postgresql_where=text("dispatched_at IS NULL")),
    )

    # Monotonic position for Server-Sent Events replay (Last-Event-ID)
    seq: Mapped[int] = mapped_column(BigInteger, Identity(), nullable=False, unique=True)
    type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict[str, Any]] = jsonb_column()
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuditEntry(CompanyScoped, db.Model):
    """Who changed what. Append-only: rows are never updated or deleted."""

    __tablename__ = "audit_log"
    __table_args__ = (Index("ix_audit_log_company_id_created_at", "company_id", "created_at"),)

    actor_kind: Mapped[str] = mapped_column(check_enum("audit_actor_kind", *ACTOR_KINDS))
    actor_id: Mapped[str | None] = mapped_column(String(64))
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    target_type: Mapped[str | None] = mapped_column(String(64))
    target_id: Mapped[str | None] = mapped_column(String(64))
    details: Mapped[dict[str, Any]] = jsonb_column()
