"""The kinds of work an employee can do, and how running one can end.

Packs (and later the core) register a kind with the function that does the work. The
engine knows nothing about what happens inside: it claims the task, calls ``run`` and
stores the result, or reacts to one of the exceptions below.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.engine.catalog.employee_spec import EmployeeSpecDoc, TaskType


class TaskStopped(Exception):
    """A run that ends without a result. ``reason`` is plain language for the owner."""

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(reason)


class TryAgainLater(TaskStopped):
    """Something temporary failed. The engine waits a little and runs the task again."""


class NeedsHelp(TaskStopped):
    """Trying again cannot help. A person has to look at it."""


@dataclass(frozen=True)
class Part:
    """One piece of work for a colleague. ``after`` names the parts that come first."""

    key: str
    # None for a part that no member does: a job, a wait, or another workflow (S36-03)
    member_id: uuid.UUID | None
    type: str
    title: str
    input: dict[str, Any] = field(default_factory=dict)
    after: tuple[str, ...] = ()
    # "work", "job", "wait" or "workflow"
    kind: str = "work"
    # The condition of the step was not true: the part is made already skipped
    skip: bool = False


class HandOut(TaskStopped):
    """Colleagues do the next parts. The task runs again when all of them are done.

    Nothing of this run is kept except ``checkpoint``: the next run may be on another
    worker, and gets it together with the results of the parts.
    """

    def __init__(self, parts: list[Part], checkpoint: dict[str, Any] | None = None) -> None:
        self.parts = parts
        self.checkpoint = checkpoint or {}
        super().__init__("Waiting for colleagues.")


class AskOwner(TaskStopped):
    """The work is done except for one action that changes something.

    The owner's rules decide whether it is done now or the owner is asked first. ``card``
    is what the owner sees next to ``summary``; cash and limits are added by the engine.
    """

    def __init__(
        self,
        action: str,
        arguments: dict[str, Any],
        *,
        summary: str,
        card: dict[str, Any],
        result: dict[str, Any],
    ) -> None:
        self.action = action
        self.arguments = arguments
        self.summary = summary
        self.card = card
        self.result = result
        super().__init__("Waiting for the owner.")


@dataclass(frozen=True)
class PartResult:
    result: dict[str, Any]
    round: int
    task_id: uuid.UUID
    # Who found it
    member_id: uuid.UUID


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
    workflow_run_id: uuid.UUID | None = None
    # What an earlier run of this task left for this one
    checkpoint: dict[str, Any] = field(default_factory=dict)
    # What colleagues found: the task's own parts, and the parts it had to wait for
    parts: dict[str, PartResult] = field(default_factory=dict)
    _steps: int = field(default=0, repr=False)

    @property
    def round(self) -> int:
        """1, and one more each time the owner wants something else."""
        return self.checkpoint.get("round", 1)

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
    # Its result tells amounts of money, which only the owner sees (decision D29)
    owner_only: bool = False
    # It can make a new request when the records changed, or when the owner wants a change
    plans_again: bool = False
    takes_changes: bool = False
    # A newer success makes older tries that need help superfluous. Not so when each task
    # is about something else, for example two different people to hire
    replaces_older: bool = True
    # The sentence with which a colleague is asked for this, shown in conversations
    asks: str | None = None
    # Work that stands in no job description, because every company has it: talking to the
    # head of the company. Only somebody whom the owner may ask does it (decision D43), so job
    # descriptions that exist already never have to change (D32, D42)
    built_in: TaskType | None = None
    # Nobody sees it in a list of work: it is between the owner and the app
    private: bool = False
    # More model calls than LIMIT_CALLS_PER_TASK for this kind only, never above
    # ``MOST_CALLS_OF_A_KIND`` (the exam of an own post asks once for each example, S47-07)
    most_calls: int | None = None


MOST_CALLS_OF_A_KIND = 30


_kinds: dict[str, TaskKind] = {}


def register_task_kinds(*kinds: TaskKind) -> None:
    for kind in kinds:
        _kinds[kind.key] = kind


def private_kinds() -> list[str]:
    """Kinds of work that no list, number or office shows."""
    return sorted(key for key, kind in _kinds.items() if kind.private)


def work_of(spec: EmployeeSpecDoc, type: str) -> TaskType | None:
    """What this job description says about a kind of work: what the job names, and after
    that what every company has. None: not part of the job."""
    kind = _kinds.get(type)
    return spec.task_type(type) or (kind.built_in if kind else None)


def label_of_step(name: str) -> str | None:
    """The words for a calculation, whichever kind of work it belongs to."""
    labels = (kind.step_labels.get(name) for kind in _kinds.values())
    return next((label for label in labels if label), None)


ABILITY_PREFIX = "ab."


def ability_key(work_key: str) -> str:
    """ "ab.fill_form.order" is the work "order" of the ability "ab.fill_form" (D174)."""
    return ".".join(work_key.split(".")[:2])


def get_task_kind(key: str) -> TaskKind | None:
    found = _kinds.get(key)
    if found is None and key.startswith(ABILITY_PREFIX):
        # Work made of an ability: one kind runs all its uses, each with its own settings
        found = _kinds.get(ability_key(key))
    return found
