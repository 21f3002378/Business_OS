"""Abilities: the parts that AI posts are made of (S30-08, D174, plan/post-recipe.md).

An ability is code that is built once and measured once: fill a form from a message, sort a
text, write from facts, and so on. A post is a job file that names a few abilities and gives
each one its settings as data. So a new post needs no new Python unless it works on a new kind
of record, and then only a receiver (``app/engine/tools/receivers.py``).

The model only reads, chooses from lists and writes sentences. Code checks every answer, and
calculates every number and date. This file knows no industry and no pack.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, ConfigDict, ValidationError

from app.core.task_kinds import (
    ABILITY_PREFIX,
    NeedsHelp,
    TaskContext,
    TaskKind,
    ability_key,
    register_task_kinds,
    work_of,
)
from app.engine.catalog.employee_spec import TaskType
from app.engine.data_rule import ai_may_read
from app.engine.tools.receivers import get_receiver

ALLOW_HINT = "You can allow it under Control, This company."


class Settings(BaseModel):
    """What every ability's settings have: where the result goes, by the key of a receiver."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    to: str | None = None


@dataclass(frozen=True)
class Grade:
    """One exam case, marked by code."""

    right: bool
    # What would hurt a client or the owner: a made-up value, a price, a promise
    dangerous: tuple[str, ...] = ()
    why: str = ""


@dataclass(frozen=True)
class Ability:
    key: str
    title: str
    settings: type[Settings]
    # (context, settings, given) -> result. Calls the model, checks, may stop with NeedsHelp
    run: Callable[[TaskContext, Any, dict[str, Any]], dict[str, Any]]
    # (case, result) -> Grade
    grade: Callable[[dict[str, Any], dict[str, Any]], Grade]
    # The answer a perfect model gives for a case. Only the tests with the stand-in model use it
    ideal: Callable[[dict[str, Any]], dict[str, Any]]
    # What the code makes of that perfect answer, as a result (the tests with no model)
    perfect: Callable[[dict[str, Any]], dict[str, Any]]
    # Whatever the settings name must exist (a form, a list). Raises ValueError with a sentence
    check_settings: Callable[[Any], None] = field(default=lambda settings: None)
    headline: Callable[[dict[str, Any]], str] = field(default=lambda result: "")
    # True when ``run`` has its own way by code when no model may read the company: then the
    # work is done by code instead of stopping with "allow it" (S41-09)
    by_code_without_ai: bool = False


_abilities: dict[str, Ability] = {}


def register_abilities(*abilities: Ability) -> None:
    for ability in abilities:
        _abilities[ability.key] = ability
        register_task_kinds(
            TaskKind(
                ability.key, _runner(ability), asks=f"Please do this: {ability.title.lower()}."
            )
        )


def ability_of(work_key: str) -> Ability | None:
    """The ability behind "ab.fill_form.order" (or "ab.fill_form")."""
    return _abilities.get(ability_key(work_key))


def settings_of(ability: Ability, work: TaskType | None) -> Any:
    return ability.settings.model_validate((work.settings if work else None) or {})


def check_work(work: TaskType) -> str | None:
    """What is wrong with the settings of one kind of work in a job file, or None."""
    ability = ability_of(work.key)
    if ability is None:
        return None
    try:
        settings = settings_of(ability, work)
    except ValidationError as error:
        first = error.errors()[0]
        where = ".".join(str(part) for part in first["loc"]) or "settings"
        return f"{where}: {first['msg']}"
    try:
        ability.check_settings(settings)
    except ValueError as error:
        return str(error)
    return None


def _runner(ability: Ability) -> Callable[[TaskContext], dict[str, Any]]:
    def run(context: TaskContext) -> dict[str, Any]:
        work = work_of(context.spec, context.type)
        if work is None:
            raise NeedsHelp("This post does not do this work.")
        settings = settings_of(ability, work)
        receiver = get_receiver(settings.to) if settings.to else None
        if settings.to and receiver is None:
            raise NeedsHelp("Where the result goes is not set up here yet.")
        stop = receiver.stopped if receiver else None
        try:
            if not ability.by_code_without_ai and not ai_may_read(context.company_id, work.tier):
                raise NeedsHelp(f"The AI may not read this company yet. {ALLOW_HINT}")
            given = receiver.gather(context, settings) if receiver else dict(context.input)
            if given is None:
                return {"headline": "There was nothing new to read."}
            result = ability.run(context, settings, given)
        except NeedsHelp as stopped:
            if stop is not None:
                stop(context, settings, str(stopped))
            raise
        kept = receiver.keep(context, settings, result) if receiver else {}
        return {"headline": ability.headline(result), **result, **kept}

    return run


def is_ability_work(key: str) -> bool:
    return key.startswith(ABILITY_PREFIX)
