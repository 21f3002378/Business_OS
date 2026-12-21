"""Media files of a client: video, sound, pictures. The bytes live in a folder (sprint 37)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, DateTime, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import CompanyScoped, check_enum, jsonb_column

MEDIA_ROLES = ("unknown", "main", "extra", "music", "voice", "logo", "other")
MEDIA_KINDS = ("video", "audio", "picture")
MEDIA_STATES = ("ready", "failed")


class MediaFile(CompanyScoped, db.Model):
    """Generic: it belongs to a thing (an order, for example) the engine does not know."""

    __tablename__ = "media_files"
    __table_args__ = (Index("ix_media_files_owner", "company_id", "owner_type", "owner_id"),)

    owner_type: Mapped[str] = mapped_column(String(40), nullable=False)
    owner_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    role: Mapped[str] = mapped_column(
        check_enum("media_role", *MEDIA_ROLES), nullable=False, default="unknown"
    )
    size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    kind: Mapped[str] = mapped_column(check_enum("media_kind", *MEDIA_KINDS), nullable=False)
    duration: Mapped[float | None] = mapped_column()
    probe: Mapped[dict[str, Any]] = jsonb_column()
    state: Mapped[str] = mapped_column(
        check_enum("media_state", *MEDIA_STATES), nullable=False, default="ready"
    )
    # After this moment the file is deleted by the daily clean-up; a pack sets it
    keep_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
