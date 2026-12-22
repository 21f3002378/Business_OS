"""The job description of an AI employee (design-v3 section 5).

Only the fields the runtime uses today. Anything unknown in a file is refused, so a
misspelt limit or tool is found when the file is loaded, not while an employee works.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal, Self

from cronsim import CronSim, CronSimError
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Key = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*$", max_length=64)]
# Names that packs register carry the pack's prefix, for example "inv.stock_report"
DottedKey = Annotated[
    str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*$", max_length=64)
]
Sentence = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]

Tier = Literal["fast", "standard", "reasoning"]
SCHEDULE_DUE = "schedule.due"
_ANY_DAY = datetime(2026, 1, 1)


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class TaskType(_Strict):
    """Work the employee accepts."""

    key: DottedKey
    # What the owner reads on the task, and on the button that asks for it
    title: Sentence
    button: Sentence | None = None
    tier: Tier
    # Work made of an ability (key "ab.<ability>.<use>") brings its settings as data (D174)
    settings: dict[str, Any] | None = None


class Schedule(_Strict):
    key: Key
    label: Sentence
    # Minute, hour, day of month, month, day of week; read in the company's time zone
    cron: str
    task_type: DottedKey

    @model_validator(mode="after")
    def check_cron(self) -> Self:
        if len(self.cron.split()) != 5:
            raise ValueError(f"schedule {self.key!r}: a cron rule has five parts")
        try:
            CronSim(self.cron, _ANY_DAY)
        except CronSimError as error:
            raise ValueError(f"schedule {self.key!r}: {error}") from error
        return self


class EventSubscription(_Strict):
    key: Key
    label: Sentence
    event_type: DottedKey
    # Values the event's payload must have
    filter: dict[str, str | int | bool] = Field(default_factory=dict)
    task_type: DottedKey
    # "day": however many events there are, one task per day (company time)
    once_per: Literal["day"] | None = None


class Limits(_Strict):
    """May only be lower than the platform's own limits (app settings), never higher."""

    max_model_calls: int | None = Field(default=None, ge=1)
    max_seconds: int | None = Field(default=None, ge=1)
    daily_budget_micros: int | None = Field(default=None, ge=0)


class EmployeeSpecDoc(_Strict):
    role: Key
    version: int = Field(ge=1)
    mission: Sentence
    responsibilities: list[Sentence] = Field(min_length=1)
    out_of_scope: list[Sentence] = Field(default_factory=list)
    tools: list[Key] = Field(default_factory=list)
    task_types: list[TaskType] = Field(min_length=1)
    schedules: list[Schedule] = Field(default_factory=list)
    event_subscriptions: list[EventSubscription] = Field(default_factory=list)
    limits: Limits = Field(default_factory=Limits)

    @model_validator(mode="after")
    def check_references(self) -> Self:
        accepted = [task_type.key for task_type in self.task_types]
        started = [*self.schedules, *self.event_subscriptions]
        for what, keys in (
            ("task type", accepted),
            ("tool", self.tools),
            ("schedule or event rule", [rule.key for rule in started]),
        ):
            twice = {key for key in keys if keys.count(key) > 1}
            if twice:
                raise ValueError(f"{what} {sorted(twice)[0]!r} is used twice")
        for rule in started:
            if rule.task_type not in accepted:
                raise ValueError(f"{rule.key!r} starts unknown work {rule.task_type!r}")
        return self

    def task_type(self, key: str) -> TaskType | None:
        return next((task_type for task_type in self.task_types if task_type.key == key), None)
