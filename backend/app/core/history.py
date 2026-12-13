"""Audit entries and events.

Both helpers only add rows to the current session. The calling service commits once,
so the business change, its audit entry and its event land in one transaction
(plan/conventions.md, design-v3 section 6).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

from pydantic_core import to_jsonable_python

from app.core.live import announce
from app.extensions import db
from app.models.history import AuditEntry, Event

ActorKind = Literal["user", "member", "system"]


@dataclass(frozen=True)
class Actor:
    """Who caused a change: a logged-in user, an employee (member) or the system."""

    kind: ActorKind
    id: str | None = None

    @classmethod
    def for_user(cls, user: Any) -> Actor:
        return cls(kind="user", id=str(user.id))

    @classmethod
    def system(cls) -> Actor:
        return cls(kind="system")


def _jsonable(value: dict[str, Any] | None) -> dict[str, Any]:
    return to_jsonable_python(value or {})


def audit(
    company_id: uuid.UUID,
    action: str,
    *,
    actor: Actor,
    target_type: str | None = None,
    target_id: Any = None,
    details: dict[str, Any] | None = None,
) -> AuditEntry:
    """Record who changed what. The audit log is append-only."""
    entry = AuditEntry(
        company_id=company_id,
        actor_kind=actor.kind,
        actor_id=actor.id,
        action=action,
        target_type=target_type,
        target_id=None if target_id is None else str(target_id),
        details=_jsonable(details),
        data_origin="system",
    )
    db.session.add(entry)
    return entry


def emit_event(
    company_id: uuid.UUID,
    event_type: str,
    payload: dict[str, Any] | None = None,
    *,
    occurred_at: datetime | None = None,
) -> Event:
    """Write an event to the outbox; the dispatcher reacts to it, and open pages hear that
    something changed.

    ``occurred_at`` is for records dated in the past; by default it is now.
    """
    event = Event(
        company_id=company_id,
        type=event_type,
        payload=_jsonable(payload),
        data_origin="system",
    )
    if occurred_at is not None:
        event.occurred_at = occurred_at
    db.session.add(event)
    announce(company_id, event_type)
    return event
