"""The ledger: every rupee in, out, promised or owed (decisions D18 and D19).

- ``income`` and ``expense`` move cash.
- ``commitment`` (we promised to pay) and ``receivable`` (someone owes us) do not;
  a later payment points at them through ``settles_id``.
- ``advance_earned`` moves a customer's advance from "held" to the owner's own money
  when the work is delivered. No cash moves.

Totals are always calculated from these rows (services/ledger.py), never stored.
"""

from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import BigInteger, CheckConstraint, Date, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import CompanyScoped, check_enum, sequence_column

LEDGER_KINDS = ("income", "expense", "commitment", "receivable", "advance_earned")
LEDGER_STATUSES = ("posted", "cancelled")
# How money came in or went out (S20-08); old rows have none
PAID_BY = ("cash", "bank", "upi", "card", "other")

# Money received before the work is done: in the bank, but not the owner's yet
CUSTOMER_ADVANCE = "customer_advance"
LEDGER_CATEGORIES = (
    "sales",
    CUSTOMER_ADVANCE,
    "owner_funds",
    "supplies",
    "wages",
    "rent",
    "utilities",
    "marketing",
    "platform_fees",
    "other",
)


class LedgerEntry(CompanyScoped, db.Model):
    """Append-only: amounts never change. Only a promise can be cancelled."""

    __tablename__ = "ledger_entries"
    __table_args__ = (
        CheckConstraint("amount_minor > 0", name="amount_positive"),
        Index("ix_ledger_entries_company_id_entry_date", "company_id", "entry_date", "seq"),
        Index("ix_ledger_entries_source", "company_id", "source_type", "source_id"),
    )

    seq: Mapped[int] = sequence_column()
    entry_date: Mapped[date] = mapped_column(Date, nullable=False)
    kind: Mapped[str] = mapped_column(check_enum("ledger_kind", *LEDGER_KINDS))
    amount_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(String(200), nullable=False)
    contact_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("contacts.id"), index=True)
    # The record behind the entry, for example a pack's order. No foreign key: the
    # universal ledger does not know pack tables (design-v3 section 4).
    source_type: Mapped[str | None] = mapped_column(String(64))
    source_id: Mapped[uuid.UUID | None] = mapped_column()
    # The commitment or receivable that this entry pays
    settles_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("ledger_entries.id"), index=True
    )
    paid_by: Mapped[str | None] = mapped_column(check_enum("ledger_paid_by", *PAID_BY))
    status: Mapped[str] = mapped_column(
        check_enum("ledger_status", *LEDGER_STATUSES),
        nullable=False,
        default="posted",
        server_default="posted",
    )
