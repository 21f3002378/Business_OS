"""Media files of a client: video, sound, pictures. The bytes live in a folder (sprint 37)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import CompanyScoped, check_enum, jsonb_column

MEDIA_ROLES = ("unknown", "main", "extra", "music", "voice", "logo", "other", "track", "camera")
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


class MediaMachine(db.Model):
    """A computer that runs a media worker. Not a company's: every company's jobs may use it."""

    __tablename__ = "media_machines"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    last_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # What the machine found out about itself (never a secret): ffmpeg, cores, memory, engines
    info: Mapped[dict[str, Any]] = jsonb_column()
    # What it can do, derived from info by code: "probe", "render", "words:small", ...
    can: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)


class MediaTranscript(CompanyScoped, db.Model):
    """The words of one file, with their times. One row for each try of each engine."""

    __tablename__ = "media_transcripts"

    file_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("media_files.id", ondelete="CASCADE"), nullable=False, index=True
    )
    engine: Mapped[str] = mapped_column(String(40), nullable=False)
    model: Mapped[str] = mapped_column(String(60), nullable=False)
    language: Mapped[str | None] = mapped_column(String(12))
    # [{"text", "start", "end", "confidence", "speaker"}]
    words: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    # The numbered phrases with their marks, made by media.phrases (P001, P002, ...)
    phrases: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB)
    # Audio seconds handled: counted for the credits of the company when a service charges
    seconds: Mapped[float] = mapped_column(nullable=False, default=0)
