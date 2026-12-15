"""What staff may not read (decision D29)."""

from flask import g

from app.core.task_kinds import get_task_kind
from app.models.work import Task


def is_hidden(task: Task) -> bool:
    """Staff see that this work happens, but none of its amounts."""
    kind = get_task_kind(task.type)
    return bool(kind and kind.owner_only) and g.company_role != "owner"
