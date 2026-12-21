"""One row for every change an admin makes, in the same transaction as the change."""

from __future__ import annotations

from typing import Any

from pydantic_core import to_jsonable_python

from app.extensions import db
from app.models.admin import AdminLog


def write(
    user_id: int,
    action: str,
    *,
    target: str | None = None,
    target_id: Any = None,
    details: dict[str, Any] | None = None,
) -> None:
    db.session.add(
        AdminLog(
            user_id=user_id,
            action=action,
            target=target,
            target_id=None if target_id is None else str(target_id),
            details=to_jsonable_python(details or {}),
        )
    )
