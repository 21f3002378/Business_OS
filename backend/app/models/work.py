"""Tasks: every piece of work is a row here (design-v3 section 6)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import ACTOR_KINDS, CompanyScoped, check_enum, jsonb_column

TASK_STATUSES = (
    "pending",
    "ready",
    "running",
    "done",
    "waiting_children",
    "waiting_approval",
    "retry_scheduled",
    "needs_help",
    "failed",
    "cancelled",
)


class Task(CompanyScoped, db.Model):
    __tablename__ = "tasks"
    __table_args__ = (
        UniqueConstraint("company_id", "idempotency_key"),
        # The tick looks up due retries by status and next_attempt_at
        Index("ix_tasks_status_next_attempt_at", "status", "next_attempt_at"),
    )

    type: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    assignee_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("members.id"), index=True)
    created_by_kind: Mapped[str] = mapped_column(check_enum("task_created_by_kind", *ACTOR_KINDS))
    created_by_id: Mapped[str | None] = mapped_column(String(64))
    parent_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("tasks.id"), index=True)
    # Foreign keys arrive with their tables (playbooks in sprint 4, projects later)
    playbook_run_id: Mapped[uuid.UUID | None] = mapped_column()
    project_id: Mapped[uuid.UUID | None] = mapped_column()
    status: Mapped[str] = mapped_column(
        check_enum("task_status", *TASK_STATUSES, length=32),
        nullable=False,
        default="pending",
        server_default="pending",
    )
    priority: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    input: Mapped[dict[str, Any]] = jsonb_column()
    result: Mapped[dict[str, Any] | None] = jsonb_column(nullable=True)
    checkpoint: Mapped[dict[str, Any] | None] = jsonb_column(nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(200))
    attempts: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    spec_version: Mapped[int | None] = mapped_column()
    # Retries and future work wait here for the tick, never as Celery countdowns
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # A worker's claim on a running task expires at this time
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
