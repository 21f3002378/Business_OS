"""The audit row and the event of one change in this pack, under the same name."""

from __future__ import annotations

import uuid
from typing import Any

from app.core.history import Actor, audit, emit_event


def note(
    company_id: uuid.UUID,
    action: str,
    target_type: str,
    target_id: uuid.UUID,
    actor: Actor,
    details: dict[str, Any],
) -> None:
    """The event says only what it is about: screens hear it, and amounts are for the owner."""
    audit(
        company_id,
        action,
        actor=actor,
        target_type=target_type,
        target_id=target_id,
        details=details,
    )
    emit_event(company_id, action, {"id": target_id})
