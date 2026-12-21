"""Company workspaces, who belongs to them, and which packs they use."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint, false, true
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import CompanyScoped, EntityMixin, check_enum, jsonb_column

MEMBERSHIP_ROLES = ("owner", "staff")
# In ``settings``: which AI service may read a real company, who agreed and when (D68)
AI_AGREEMENT = "ai_agreement"
# In ``settings``: the owner agreed that speaking and listening may send sound to the browser's
# maker (S15-08)
SPEECH_AGREEMENT = "speech_agreement"
# In ``settings``: the owner agreed that the sound of a video goes to ElevenLabs (S37-06, D187)
ELEVENLABS_AGREEMENT = "elevenlabs_agreement"
# Raise it when the text changes: everybody is asked again
SPEECH_VERSION = 1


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
    # Only a description so far: the owner has not created the company yet
    draft: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())
    # Hidden and asleep, but nothing is deleted (decision D52)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CompanyPlan(CompanyScoped, db.Model):
    """How a company came to be: what the owner wrote, answered and chose.

    What was read in the text is the result of the task. How far the plan is, and what is
    proposed, is worked out from all this each time (app/services/drafts.py).
    """

    __tablename__ = "company_plans"
    __table_args__ = (UniqueConstraint("company_id"),)

    description: Mapped[str] = mapped_column(Text, nullable=False)
    # The owner ticks everything; no model reads the text
    by_hand: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())
    task_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("tasks.id"))
    # Yes or no to each question that was asked; null until they are answered
    answers: Mapped[dict[str, Any] | None] = jsonb_column(nullable=True)
    # What the owner pressed "Create" with
    chosen: Mapped[dict[str, Any] | None] = jsonb_column(nullable=True)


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
