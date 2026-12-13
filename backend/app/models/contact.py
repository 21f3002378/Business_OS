"""Contacts: the customers, suppliers, clients and partners of a company."""

from __future__ import annotations

from sqlalchemy import Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import CompanyScoped, check_enum

CONTACT_KINDS = ("customer", "supplier", "client", "partner")
# Paused: no new orders for now. Archived: kept for the records, never deleted.
CONTACT_STATUSES = ("active", "paused", "archived")


class Contact(CompanyScoped, db.Model):
    __tablename__ = "contacts"
    __table_args__ = (Index("ix_contacts_company_id_name", "company_id", "name"),)

    kind: Mapped[str] = mapped_column(check_enum("contact_kind", *CONTACT_KINDS))
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str | None] = mapped_column(String(254))
    phone: Mapped[str | None] = mapped_column(String(32))
    notes: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(
        check_enum("contact_status", *CONTACT_STATUSES),
        nullable=False,
        default="active",
        server_default="active",
    )
