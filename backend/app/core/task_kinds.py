"""The kinds of work an employee can do, and how running one can end.

Packs (and later the core) register a kind with the function that does the work. The
engine knows nothing about what happens inside: it claims the task, calls ``run`` and
stores the result, or reacts to one of the three exceptions below.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.core.employee_spec import EmployeeSpecDoc


class TaskStopped(Exception):
    """A run that ends without a result. ``reason`` is plain language for the owner."""

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(reason)


class TryAgainLater(TaskStopped):
    """Something temporary failed. The engine waits a little and runs the task again."""


class NeedsHelp(TaskStopped):
    """Trying again cannot help. A person has to look at it."""


class WaitUntil(TaskStopped):
    """Nothing failed, but it may not go on before ``until``, for example a daily limit."""

    def __init__(self, until: datetime, reason: str) -> None:
        self.until = until
        super().__init__(reason)


@dataclass
class TaskContext:
    """One attempt at a task, handed to the code that does the work."""

    company_id: uuid.UUID
    task_id: uuid.UUID
    run_id: uuid.UUID
    member_id: uuid.UUID
    type: str
    input: dict[str, Any]
    attempt: int
    # The specification version the task started with
    spec: EmployeeSpecDoc
    # time.monotonic() value after which nothing new may start
    deadline: float
    _steps: int = field(default=0, repr=False)

    def next_step(self) -> int:
        self._steps += 1
        return self._steps


@dataclass(frozen=True)
class TaskKind:
    """``run`` returns the result. Its ``headline``, if any, is shown in lists of tasks."""

    key: str
    run: Callable[[TaskContext], dict[str, Any]]
    # What the owner reads for the calculations it records, by step name
    step_labels: Mapping[str, str] = field(default_factory=dict)


_kinds: dict[str, TaskKind] = {}


def register_task_kinds(*kinds: TaskKind) -> None:
    for kind in kinds:
        _kinds[kind.key] = kind


def get_task_kind(key: str) -> TaskKind | None:
    return _kinds.get(key)
