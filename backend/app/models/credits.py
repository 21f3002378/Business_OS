"""The book of credits, one wallet for each owner (sprint 13).

Not company scoped: a wallet belongs to a login and pays for all of its companies. Entries are
only added, never changed: a mistake is corrected by one more entry. The balance is their sum.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import check_enum, sequence_column

ENTRY_KINDS = ("start", "added", "correction", "booked", "given_back")


class Wallet(db.Model):
    """One for each login. Its row is the lock for everything in this wallet."""

    __tablename__ = "wallets"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False, unique=True)
    # A limit of AI calls a day for this owner; null means the setting of the whole app
    calls_a_day: Mapped[int | None] = mapped_column()
    # More calls a day up to an end date (the last day counts), given by the admin (D110)
    calls_bonus: Mapped[int | None] = mapped_column()
    calls_bonus_until: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=db.func.now()
    )


class CreditEntry(db.Model):
    __tablename__ = "credit_entries"
    __table_args__ = (
        # A wallet starts once
        Index(
            "uq_credit_entries_one_start",
            "wallet_id",
            unique=True,
            postgresql_where=text("kind = 'start'"),
        ),
        Index("ix_credit_entries_wallet_id_seq", "wallet_id", "seq"),
        Index("ix_credit_entries_task_id", "task_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    seq: Mapped[int] = sequence_column()
    wallet_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("wallets.id"), nullable=False)
    kind: Mapped[str] = mapped_column(check_enum("credit_entry_kind", *ENTRY_KINDS, length=16))
    # With sign: work takes away, a recharge adds
    credits: Mapped[int] = mapped_column(nullable=False)
    task_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("tasks.id"))
    company_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("companies.id"))
    # The same request twice is one entry
    request_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    note: Mapped[str | None] = mapped_column(String(300))
    by_id: Mapped[int | None] = mapped_column(ForeignKey("user.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=db.func.now()
    )


class CreditPrice(db.Model):
    """What a kind of work costs from a day on. Before the first row the file counts."""

    __tablename__ = "credit_prices"
    __table_args__ = (
        UniqueConstraint("kind_of_work", "valid_from"),
        CheckConstraint("credits >= 0", name="price_not_negative"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    kind_of_work: Mapped[str] = mapped_column(String(64), nullable=False)
    credits: Mapped[int] = mapped_column(nullable=False)
    valid_from: Mapped[date] = mapped_column(Date, nullable=False)


class CreditRequest(db.Model):
    """ "Please add credits", from an owner. One open request for each wallet."""

    __tablename__ = "credit_requests"
    __table_args__ = (
        Index(
            "uq_credit_requests_one_open",
            "wallet_id",
            unique=True,
            postgresql_where=text("answered_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    wallet_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("wallets.id"), nullable=False)
    note: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=db.func.now()
    )
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    entry_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("credit_entries.id"))
