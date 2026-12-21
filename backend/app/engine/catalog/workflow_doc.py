"""A playbook: who leads a process, who does which part, and in which order (decision D42).

Like a job description it is configuration. Anything unknown in a file is refused, so a
mistake is found when the file is loaded, not in the middle of the work.
"""

from __future__ import annotations

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.engine.catalog.employee_spec import DottedKey, Key, Sentence


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Lead(_Strict):
    # The key of a member in the company template
    role: Key
    task_type: DottedKey


class Step(Lead):
    key: Key
    # The steps that must be done first
    after: list[Key] = Field(default_factory=list)
    # Not done again when the leader needs a second round, for example after a change
    only_once: bool = False


class StartsWhen(_Strict):
    key: Key
    label: Sentence
    event_type: DottedKey
    filter: dict[str, str | int | bool] = Field(default_factory=dict)
    once_per: Literal["day"] | None = None


class PlaybookDoc(_Strict):
    key: Key
    version: int = Field(ge=1)
    title: Sentence
    lead: Lead
    # Given to every part, for example for how many days to buy
    settings: dict[Key, str | int | bool] = Field(default_factory=dict)
    # What one run is about, for example "enquiry_id": runs about different things go on side
    # by side, and every part is told which one. Without it only one run is open at a time
    one_for_each: Key | None = None
    starts_when: list[StartsWhen] = Field(default_factory=list)
    steps: list[Step] = Field(min_length=1)

    @model_validator(mode="after")
    def check_steps(self) -> Self:
        keys = [step.key for step in self.steps]
        if len(set(keys)) < len(keys):
            raise ValueError("two steps have the same key")
        left = {step.key: set(step.after) for step in self.steps}
        for step in self.steps:
            unknown = set(step.after) - set(keys)
            if unknown:
                raise ValueError(f"{step.key!r} waits for unknown step {sorted(unknown)[0]!r}")
            if (step.role, step.task_type) == (self.lead.role, self.lead.task_type):
                raise ValueError(f"{step.key!r} gives the work back to the leader")
        if self.one_for_each and self.starts_when:
            raise ValueError("an event cannot say what the run is about")
        while left:
            free = [key for key, after in left.items() if not after]
            if not free:
                raise ValueError(f"the steps wait for each other in a circle: {sorted(left)}")
            left = {key: after - set(free) for key, after in left.items() if key not in free}
        return self
