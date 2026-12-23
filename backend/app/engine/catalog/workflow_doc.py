"""A workflow: who leads a run, and the steps of it in order (decision D42, D180, D181).

Like a job description it is configuration. Anything unknown in a file is refused, so a
mistake is found when the file is loaded, not in the middle of the work.

A step is one of four kinds: ``work`` (a post does it, the default, so old files load), ``job``
(a machine does it, no AI), ``wait`` (nobody does it: it waits for an event about this run) and
``workflow`` (another workflow does it as a child run).
"""

from __future__ import annotations

from typing import Annotated, Any, Literal, Self

from cronsim import CronSim, CronSimError
from pydantic import AliasChoices, BaseModel, ConfigDict, Field, model_validator

from app.engine.catalog.employee_spec import _ANY_DAY, DottedKey, Key, Sentence

FactValue = bool | int | str


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Lead(_Strict):
    # The key of a member in the company template
    role: Key
    task_type: DottedKey


class When(_Strict):
    """A condition on one fact. Conditions read only facts; code decides (D31)."""

    fact: Key
    equals: FactValue | None = None
    in_: list[FactValue] | None = Field(default=None, alias="in")
    above: int | None = None
    is_set: bool | None = None

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    @model_validator(mode="after")
    def one_test(self) -> Self:
        given = [
            name
            for name, value in (
                ("equals", self.equals),
                ("in", self.in_),
                ("above", self.above),
                ("is_set", self.is_set),
            )
            if value is not None
        ]
        if len(given) != 1:
            raise ValueError(
                f"the condition on {self.fact!r} needs exactly one of equals, in, above, is_set"
            )
        return self


class _StepBase(_Strict):
    key: Key
    # The steps that must be done first
    after: list[Key] = Field(default_factory=list)
    # Not done again when the leader needs a second round, for example after a change
    only_once: bool = False
    # The step is skipped (and counts as done) when the condition is not true
    when: When | None = None


class WorkStep(_StepBase, Lead):
    kind: Literal["work"] = "work"
    # The post may be missing: without it the step is skipped, and the workflow still runs
    # (S41-09: the picture picker of a talking-head video). Code does its work then
    optional: bool = False
    # Switched off in the company's own version (S47-04, D302): skipped as a step whose post is
    # missing. Only an optional step may be switched off
    off: bool = False

    @model_validator(mode="after")
    def only_optional_off(self) -> Self:
        if self.off and not self.optional:
            raise ValueError(f"{self.key!r}: only an optional step can be switched off")
        return self


class JobStep(_StepBase):
    kind: Literal["job"]
    # The key of a job a pack registered, for example "media.probe"
    job: DottedKey
    settings: dict[Key, str | int | bool] = Field(default_factory=dict)


class WaitStep(_StepBase):
    kind: Literal["wait"]
    # The event that ends the wait, when it is about this run's subject
    event_type: DottedKey
    remind_after_hours: int | None = Field(default=None, ge=1)
    default_after_hours: int | None = Field(default=None, ge=1)
    # The result when the time has passed: both or neither of default_after_hours and default
    default: dict[str, Any] | None = None

    @model_validator(mode="after")
    def default_goes_with_its_time(self) -> Self:
        if (self.default_after_hours is None) != (self.default is None):
            raise ValueError(f"{self.key!r}: default_after_hours and default go together")
        return self


class CallStep(_StepBase):
    kind: Literal["workflow"]
    # The key of the workflow that does it
    workflow: Key
    # "same", or the key of a subject maker a pack registered, for example "internal_order"
    subject: Key = "same"
    settings: dict[Key, str | int | bool] = Field(default_factory=dict)


Step = Annotated[WorkStep | JobStep | WaitStep | CallStep, Field(discriminator="kind")]


class StartsWhen(_Strict):
    key: Key
    label: Sentence
    event_type: DottedKey
    filter: dict[str, str | int | bool] = Field(default_factory=dict)
    once_per: Literal["day"] | None = None
    # The field of the event's payload that names what the run is about
    about_from: Key | None = None


class WorkflowSchedule(_Strict):
    """A run by the clock (S45-02, D271): installed as a schedule rule that starts the workflow."""

    key: Key
    label: Sentence
    # Minute, hour, day of month, month, day of week; read in the company's time zone
    cron: str

    @model_validator(mode="after")
    def check_cron(self) -> Self:
        if len(self.cron.split()) != 5:
            raise ValueError(f"schedule {self.key!r}: a cron rule has five parts")
        try:
            CronSim(self.cron, _ANY_DAY)
        except CronSimError as error:
            raise ValueError(f"schedule {self.key!r}: {error}") from error
        return self


# The end of a setting's key that holds an amount of money: never offered to change (D302)
AMOUNT = "_minor"


class Changeable(_Strict):
    """A setting the owner may change in his own version (S47-04, D302): a whole number within
    the bounds of the file. Never an amount."""

    key: Key
    label: Sentence
    # The label in Hindi (D148)
    hi: Sentence | None = None
    unit: Literal["days", "count"]
    lowest: int = Field(ge=0)
    highest: int = Field(ge=1)
    default: int

    @model_validator(mode="after")
    def check_bounds(self) -> Self:
        if self.key.endswith(AMOUNT):
            raise ValueError(f"{self.key!r} holds an amount; an amount is not offered to change")
        if not self.lowest <= self.default <= self.highest:
            raise ValueError(f"{self.key!r}: the default must be within lowest and highest")
        return self


class WorkflowDoc(_Strict):
    key: Key
    version: int = Field(ge=1)
    title: Sentence
    lead: Lead
    # Given to every part, for example for how many days to buy
    settings: dict[Key, str | int | bool] = Field(default_factory=dict)
    # What one run is about, for example "enquiry_id": runs about different things go on side
    # by side, and every part is told which one. Without it only one run is open at a time.
    # Old files and rows say "one_for_each".
    about: Key | None = Field(default=None, validation_alias=AliasChoices("about", "one_for_each"))
    # The key of a reader of facts a pack registered, for the conditions of the steps
    facts_from: Key | None = None
    starts_when: list[StartsWhen] = Field(default_factory=list)
    # Runs by the clock. A run by the clock is about nothing, so not with ``about``
    schedules: list[WorkflowSchedule] = Field(default_factory=list)
    steps: list[Step] = Field(min_length=1)
    # The settings the owner may change in his own version (S47-04). Empty: none
    may_change: list[Changeable] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def old_steps_are_work(cls, data: Any) -> Any:
        if isinstance(data, dict) and isinstance(data.get("steps"), list):
            data = {
                **data,
                "steps": [
                    {"kind": "work", **step}
                    if isinstance(step, dict) and "kind" not in step
                    else step
                    for step in data["steps"]
                ],
            }
        return data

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
            if isinstance(step, WorkStep) and (step.role, step.task_type) == (
                self.lead.role,
                self.lead.task_type,
            ):
                raise ValueError(f"{step.key!r} gives the work back to the leader")
            if step.when and step.when.fact and not self.facts_from:
                raise ValueError(
                    f"{step.key!r} has a condition, but the workflow has no facts_from"
                )
            if isinstance(step, WaitStep) and not self.about:
                raise ValueError(f"{step.key!r} waits for an event, so the workflow needs 'about'")
            if isinstance(step, CallStep) and step.workflow == self.key:
                raise ValueError(f"{step.key!r} calls its own workflow")
        for rule in self.starts_when:
            if self.about and not rule.about_from:
                raise ValueError("an event cannot say what the run is about without 'about_from'")
            if rule.about_from and not self.about:
                raise ValueError("'about_from' needs 'about'")
        if self.schedules and self.about:
            raise ValueError(
                "a run by the clock is about nothing: a workflow with 'about' has no schedules"
            )
        clocks = [rule.key for rule in self.schedules]
        both = set(clocks) & {rule.key for rule in self.starts_when}
        if len(set(clocks)) < len(clocks) or both:
            raise ValueError("two rules that start the workflow have the same key")
        changeable = [each.key for each in self.may_change]
        if len(set(changeable)) < len(changeable):
            raise ValueError("a setting that may be changed is there twice")
        for each in self.may_change:
            value = self.settings.get(each.key, each.default)
            if not isinstance(value, int) or isinstance(value, bool):
                raise ValueError(f"the setting {each.key!r} must be a whole number")
            if not each.lowest <= value <= each.highest:
                raise ValueError(f"the setting {each.key!r} is outside its bounds")
        while left:
            free = [key for key, after in left.items() if not after]
            if not free:
                raise ValueError(f"the steps wait for each other in a circle: {sorted(left)}")
            left = {key: after - set(free) for key, after in left.items() if key not in free}
        return self

    @property
    def work_steps(self) -> list[WorkStep]:
        return [step for step in self.steps if isinstance(step, WorkStep)]

    @property
    def needed_work_steps(self) -> list[WorkStep]:
        """The work steps whose post must be there for the workflow to run."""
        return [step for step in self.work_steps if not step.optional]
