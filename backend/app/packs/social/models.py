"""Tables of the social pack, all prefixed ``social_`` (S46-03, D285).

A month's plan is a proposal until the owner's **Use this plan**; its posts move forward through
their states (``app/packs/social/posts.py``). No row is ever deleted: a newer plan of the same
month makes an older one ``outdated``.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import Date, DateTime, ForeignKey, Index, String, false, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import CompanyScoped, check_enum, jsonb_column, sequence_column

PLAN_STATES = ("proposed", "accepted", "outdated")
POST_STATES = (
    "proposed",
    "skipped",
    "planned",
    "waiting_for_clip",
    "written",
    "ready",
    "posted",
    "outdated",
)


class SocialPlan(CompanyScoped, db.Model):
    """One month's plan of posts: the goals and fact lines it was made from, copied."""

    __tablename__ = "social_plans"
    __table_args__ = (
        Index("ix_social_plans_company_created", "company_id", "created_at"),
        Index("ix_social_plans_company_state", "company_id", "state"),
    )

    seq: Mapped[int] = sequence_column()
    # Zoya's task that made it; none for a plan made by code alone
    task_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("tasks.id"), index=True)
    # The first day of the month planned
    month: Mapped[date] = mapped_column(Date, nullable=False)
    # [{"id", "key", "text"}], copied
    goals: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    # [{"id", "text"}]: the lines of what worked that the plan read, copied
    facts: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    # Code's own plan: the model's answer had no valid pick
    by_code: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())
    state: Mapped[str] = mapped_column(
        check_enum("social_plan_state", *PLAN_STATES), nullable=False, default="proposed"
    )
    # The owner who pressed Use this plan (a user id, D249)
    decided_by: Mapped[int | None] = mapped_column(nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SocialPost(CompanyScoped, db.Model):
    """One post of a plan: where, which day, what it shows, why, and later its texts."""

    __tablename__ = "social_posts"
    __table_args__ = (
        Index("ix_social_posts_company_created", "company_id", "created_at"),
        Index("ix_social_posts_company_day", "company_id", "day"),
        Index("ix_social_posts_company_state", "company_id", "state"),
    )

    seq: Mapped[int] = sequence_column()
    plan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("social_plans.id"), nullable=False, index=True
    )
    # A key of catalog/social/platforms.json, and one of its formats
    platform: Mapped[str] = mapped_column(String(30), nullable=False)
    format: Mapped[str] = mapped_column(String(30), nullable=False)
    # The slot's day and the platform's usual time (shown only), both code's
    day: Mapped[date] = mapped_column(Date, nullable=False)
    at: Mapped[str] = mapped_column(String(5), nullable=False, default="", server_default="")
    # Code's line and its source: {"id", "kind", "text", "shape", "title", "about",
    # "source": {"type": "order" | "clip" | "item", "id", "file_ids", "link"}}
    material: Mapped[dict[str, Any]] = jsonb_column()
    # A new short clip asked of the video team after the owner's press
    new_clip: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())
    clip_file_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("media_files.id"))
    # The cited goal and fact sentences, copied
    because: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    # {label: text}, and whether they are code's plain texts
    texts: Mapped[dict[str, Any]] = jsonb_column()
    texts_plain: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())
    show_price: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())
    state: Mapped[str] = mapped_column(
        check_enum("social_post_state", *POST_STATES, length=20),
        nullable=False,
        default="proposed",
    )
    # The owner's mark I posted it (D103): the app never posts
    posted_by: Mapped[int | None] = mapped_column(nullable=True)
    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    posted_link: Mapped[str | None] = mapped_column(String(300), nullable=True)
    # The numbers of the newest export that matched it (S46-10)
    numbers: Mapped[dict[str, Any]] = jsonb_column()
