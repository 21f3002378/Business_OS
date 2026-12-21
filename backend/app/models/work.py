"""Work: tasks, what triggers them, and what happened while they ran (design-v3 section 6)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    text,
    true,
)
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
    # Work that a person was given (sprint 12)
    "given",
    "started",
    "handed_in",
    "sent_back",
    # Work that waits until the owner has credits (sprint 13)
    "waiting_credits",
    # A part of a workflow that waits for an event about its run, or that a condition skipped
    "waiting",
    "skipped",
)
PART_KINDS = ("work", "job", "wait", "workflow")
OWNER_MARKS = ("right", "wrong")


class Task(CompanyScoped, db.Model):
    __tablename__ = "tasks"
    __table_args__ = (
        UniqueConstraint("company_id", "idempotency_key"),
        # The tick looks up due retries by status and next_attempt_at
        Index("ix_tasks_status_next_attempt_at", "status", "next_attempt_at"),
        # The dispatcher looks for the wait that an event ends
        Index(
            "ix_tasks_waits",
            "company_id",
            "wait_event",
            "wait_subject",
            postgresql_where=text("status = 'waiting'"),
        ),
    )

    type: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    assignee_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("members.id"), index=True)
    created_by_kind: Mapped[str] = mapped_column(check_enum("task_created_by_kind", *ACTOR_KINDS))
    created_by_id: Mapped[str | None] = mapped_column(String(64))
    parent_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("tasks.id"), index=True)
    workflow_run_id: Mapped[uuid.UUID | None] = mapped_column(
        "playbook_run_id", ForeignKey("playbook_runs.id"), index=True
    )
    # The foreign key arrives with the projects table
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
    # Counts claims. The worker that holds the latest one is the only one that may finish
    attempts: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    # Failures in a row. Waiting for a limit to reset is not a failure
    failures: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    # Why it waits or needs help, in plain words
    status_reason: Mapped[str | None] = mapped_column(String(500))
    spec_version: Mapped[int | None] = mapped_column()
    # Retries and future work wait here for the tick, never as Celery countdowns
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # A worker's claim on a running task expires at this time
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # What the owner thinks of the finished work, and why
    owner_mark: Mapped[str | None] = mapped_column(check_enum("task_owner_mark", *OWNER_MARKS))
    owner_note: Mapped[str | None] = mapped_column(String(500))
    # What kind of part of a workflow this is. Work is done by a post; the others by no member
    part_kind: Mapped[str] = mapped_column(
        check_enum("task_part_kind", *PART_KINDS),
        nullable=False,
        default="work",
        server_default="work",
    )
    # A wait ends when an event of this type arrives about this subject ("order_id=7")
    wait_event: Mapped[str | None] = mapped_column(String(64))
    wait_subject: Mapped[str | None] = mapped_column(String(200))
    # When the wait sends its reminder once, and when it ends by itself
    remind_on: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    default_on: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


TRIGGER_KINDS = ("schedule", "event")
# The stored value of "start a workflow" is the old word: rows and the check in the database use it
TRIGGER_ACTIONS = ("create_task", "start_playbook")
RUN_STATUSES = ("running", "done", "failed", "waiting", "abandoned")
STEP_KINDS = ("model", "tool", "code")


class TaskDependency(CompanyScoped, db.Model):
    """One part of a bigger task that can only start when another part is done."""

    __tablename__ = "task_dependencies"
    __table_args__ = (UniqueConstraint("task_id", "depends_on_id"),)

    task_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tasks.id"), nullable=False)
    depends_on_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tasks.id"), nullable=False, index=True
    )


class Workflow(CompanyScoped, db.Model):
    """A process of the company: who leads it, who does which part, in which order."""

    __tablename__ = "playbooks"
    __table_args__ = (UniqueConstraint("company_id", "key"),)

    key: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[int] = mapped_column(nullable=False)
    definition: Mapped[dict[str, Any]] = jsonb_column()
    enabled: Mapped[bool] = mapped_column(nullable=False, default=True, server_default=true())


class WorkflowRun(CompanyScoped, db.Model):
    """One time the process ran. How far it is can be read from the leader's task."""

    __tablename__ = "playbook_runs"

    workflow_id: Mapped[uuid.UUID] = mapped_column(
        "playbook_id", ForeignKey("playbooks.id"), nullable=False, index=True
    )
    # What started it, in plain words; None when the owner asked
    because: Mapped[str | None] = mapped_column(String(300))
    # The version of the workflow when the run started
    version: Mapped[int] = mapped_column(nullable=False, default=1, server_default="1")
    # The part of a parent run that this run does (a step of kind "workflow")
    # (No foreign key: tasks and runs already point at each other, and the data of a company must
    # stay possible to delete in any order.)
    part_id: Mapped[uuid.UUID | None] = mapped_column(index=True)


class Trigger(CompanyScoped, db.Model):
    """ "When this happens, create this task": a schedule or a kind of event."""

    __tablename__ = "triggers"
    __table_args__ = (
        UniqueConstraint("company_id", "key"),
        # The tick looks for schedules that are due
        Index(
            "ix_triggers_due", "next_run_at", postgresql_where=text("enabled AND kind = 'schedule'")
        ),
    )

    key: Mapped[str] = mapped_column(String(100), nullable=False)
    kind: Mapped[str] = mapped_column(check_enum("trigger_kind", *TRIGGER_KINDS))
    # Five cron fields, read in the company's time zone
    cron: Mapped[str | None] = mapped_column(String(64))
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    event_type: Mapped[str | None] = mapped_column(String(64))
    # Payload values an event must have; empty means every event of the type
    filter: Mapped[dict[str, Any]] = jsonb_column()
    action: Mapped[str] = mapped_column(check_enum("trigger_action", *TRIGGER_ACTIONS))
    # What to create (task type, title, the member who does it), or which workflow to start
    target: Mapped[dict[str, Any]] = jsonb_column()
    enabled: Mapped[bool] = mapped_column(nullable=False, default=True, server_default=true())


class Run(CompanyScoped, db.Model):
    """One attempt at a task."""

    __tablename__ = "runs"
    __table_args__ = (UniqueConstraint("task_id", "attempt"),)

    task_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tasks.id"), nullable=False)
    member_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("members.id"), index=True)
    attempt: Mapped[int] = mapped_column(nullable=False)
    status: Mapped[str] = mapped_column(
        check_enum("run_status", *RUN_STATUSES), nullable=False, default="running"
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    tokens_in: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    tokens_out: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    # Millionths of a US dollar at the paid price, also while a provider is free
    cost_micros: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    error: Mapped[str | None] = mapped_column(String(500))


class RunStep(CompanyScoped, db.Model):
    """One model call, tool call or calculation inside a run."""

    __tablename__ = "run_steps"
    __table_args__ = (
        UniqueConstraint("run_id", "seq"),
        # The limits add up today's and this month's model calls
        Index("ix_run_steps_kind_created_at", "kind", "created_at"),
    )

    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("runs.id"), nullable=False)
    seq: Mapped[int] = mapped_column(nullable=False)
    kind: Mapped[str] = mapped_column(check_enum("run_step_kind", *STEP_KINDS))
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    input: Mapped[dict[str, Any] | None] = jsonb_column(nullable=True)
    output: Mapped[dict[str, Any] | None] = jsonb_column(nullable=True)
    error: Mapped[str | None] = mapped_column(String(500))
    # Model calls only
    tier: Mapped[str | None] = mapped_column(String(16))
    provider: Mapped[str | None] = mapped_column(String(32))
    model: Mapped[str | None] = mapped_column(String(100))
    tokens_in: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    tokens_out: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    cost_micros: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    latency_ms: Mapped[int | None] = mapped_column()
