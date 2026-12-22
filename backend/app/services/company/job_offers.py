"""What an AI employee can be hired for, and what none may ever do (decisions D45, D49).

Configuration in ``catalog/hiring``: the factory only combines work that the core and the packs
registered. Everything an employee may see and do is copied from here, never written by a model.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from flask import current_app
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.engine.catalog.employee_spec import DottedKey, EmployeeSpecDoc, Key, Sentence, TaskType
from app.engine.packs import registered_packs
from app.engine.tools.registry import get_action, get_tool
from app.services.company.specs import RoleError, check_names

Every = Literal["day", "weekday", "week", "month"]
Weekday = Literal["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


class HiringDataError(ValueError):
    """A file in ``catalog/hiring`` is broken. Raised when it is loaded; the tests load them."""


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class WorkTime(_Strict):
    """When work is done. Not later than the 28th, so that it happens every month."""

    every: Every
    weekday: Weekday | None = None
    day_of_month: int | None = Field(default=None, ge=1, le=28)
    hour: int = Field(ge=0, le=23)

    @model_validator(mode="after")
    def check_day(self) -> Self:
        if (self.every == "week") != (self.weekday is not None):
            raise ValueError("a weekday belongs to weekly work, and only there")
        if (self.every == "month") != (self.day_of_month is not None):
            raise ValueError("a day of the month belongs to monthly work, and only there")
        return self


class JobOffer(_Strict):
    """One kind of work, with everything the job description says about it."""

    key: Key
    for_model: Sentence
    for_owner: Sentence
    job_title: Sentence
    purpose: Sentence
    # Only offered to companies that use this pack
    pack: Key | None = None
    # The department it belongs to, where the company has it
    department: Key
    task_type: TaskType
    responsibilities: list[Sentence] = Field(min_length=1)
    out_of_scope: list[Sentence] = Field(default_factory=list)
    tools: list[Key] = Field(min_length=1)
    usual_time: WorkTime

    @property
    def kind(self) -> DottedKey:
        return self.task_type.key


class Refusal(_Strict):
    key: Key
    for_model: Sentence
    reason: Sentence


class _Work(_Strict):
    offers: list[JobOffer] = Field(min_length=1)


class _Refusals(_Strict):
    refusals: list[Refusal] = Field(min_length=1)


class _Names(_Strict):
    names: list[Sentence] = Field(min_length=10)


class HiringData(_Strict):
    offers: list[JobOffer]
    refusals: list[Refusal]
    names: list[str]


def load_hiring_data(directory: str | Path) -> HiringData:
    """Read the three files and check that everything they name exists."""
    folder = Path(directory)

    def read(model: type[BaseModel], name: str) -> dict:
        try:
            return dict(model.model_validate_json((folder / name).read_text(encoding="utf-8")))
        except (OSError, ValueError) as error:
            raise HiringDataError(f"{name} is not valid: {error}") from error

    data = HiringData(
        **read(_Work, "work.json"), **read(_Refusals, "refusals.json"), **read(_Names, "names.json")
    )
    for what, values in (
        ("work", [offer.key for offer in data.offers]),
        ("kind of work", [offer.kind for offer in data.offers]),
        ("refusal", [refusal.key for refusal in data.refusals]),
        ("name", data.names),
    ):
        twice = {value for value in values if values.count(value) > 1}
        if twice:
            raise HiringDataError(f"the {what} {sorted(twice)[0]!r} is there twice")
    for offer in data.offers:
        _check_offer(offer)
    return data


def _check_offer(offer: JobOffer) -> None:
    if offer.pack and offer.pack not in registered_packs():
        raise HiringDataError(f"{offer.key}: unknown pack {offer.pack!r}")
    try:
        # A job with only this work has to be a valid job
        check_names(
            EmployeeSpecDoc(
                role=offer.key,
                version=1,
                mission=offer.purpose,
                responsibilities=offer.responsibilities,
                out_of_scope=offer.out_of_scope,
                tools=offer.tools,
                task_types=[offer.task_type],
            )
        )
    except (RoleError, ValueError) as error:
        raise HiringDataError(f"{offer.key}: {error}") from error
    for name in offer.tools:
        tool = get_tool(name) or get_action(name)
        if tool.pack and tool.pack != offer.pack:
            raise HiringDataError(f"{offer.key}: {name!r} needs the pack {tool.pack!r}")


_cached = lru_cache(maxsize=4)(load_hiring_data)


def hiring_data() -> HiringData:
    return _cached(current_app.config["HIRING_DATA_DIR"])


def offers_for(packs: set[str]) -> list[JobOffer]:
    """The work a company with these packs can hire for."""
    return [offer for offer in hiring_data().offers if offer.pack is None or offer.pack in packs]
