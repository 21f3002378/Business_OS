"""What a pack adds to the work of a person: the brief and the checklist of a piece of a job
(S32-04). The core asks; a pack answers. This file knows no pack."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from typing import Any

WorkView = Callable[[uuid.UUID, uuid.UUID], dict[str, Any] | None]
_views: list[WorkView] = []


def register_work_views(*views: WorkView) -> None:
    for view in views:
        if view not in _views:
            _views.append(view)


def work_view(company_id: uuid.UUID, task_id: uuid.UUID) -> dict[str, Any] | None:
    for view in _views:
        if (found := view(company_id, task_id)) is not None:
            return found
    return None
