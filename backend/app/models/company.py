"""Company workspaces, who belongs to them, and which packs they use."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, false, true
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import CompanyScoped, EntityMixin, check_enum, jsonb_column

MEMBERSHIP_ROLES = ("owner", "staff")


class Company(EntityMixin, db.Model):
    """The root of a workspace. A template's content is copied in at creation."""

    __tablename__ = "companies"

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    template_key: Mapped[str] = mapped_column(String(64), nullable=False)
    template_version: Mapped[int] = mapped_column(nullable=False)
    is_sample: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())
    timezone: Mapped[str] = mapped_column(String(64), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    settings: Mapped[dict[str, Any]] = jsonb_column()
    # Hidden and asleep, but nothing is deleted (decision D52)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Membership(CompanyScoped, db.Model):
    """A login's role in one company. One user can belong to several companies."""

    __tablename__ = "memberships"
    __table_args__ = (UniqueConstraint("company_id", "user_id"),)

    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False, index=True)
    role: Mapped[str] = mapped_column(check_enum("membership_role", *MEMBERSHIP_ROLES))


class CompanyPack(CompanyScoped, db.Model):
    """A capability pack (for example inventory) enabled for a company."""

    __tablename__ = "company_packs"
    __table_args__ = (UniqueConstraint("company_id", "pack_key"),)

    pack_key: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[int] = mapped_column(nullable=False)
    enabled: Mapped[bool] = mapped_column(nullable=False, default=True, server_default=true())
