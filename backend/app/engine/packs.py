"""The pack contract (design-v3 section 3).

A capability pack adds tables, routes, extra-field record types, key numbers, events,
tools and kinds of work for some industries. Packs import the core; the core never imports a pack.
It only knows what packs registered here (``app.packs.load_packs`` runs when the app
starts).
"""

from __future__ import annotations

import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date
from functools import wraps
from typing import Any

from flask import Blueprint, g
from sqlalchemy import select

from app.core.errors import NotFoundError
from app.core.insights import Insight, register_insights
from app.core.key_numbers import KeyNumber, register_key_numbers
from app.core.looks import Look, Urgent, register_looks, register_urgent
from app.core.task_kinds import TaskKind, register_task_kinds
from app.core.work_views import register_work_ticks, register_work_views
from app.core.writing import WriteKind, register_write_kinds
from app.engine.tools.analysis.datasets import Dataset, register_datasets
from app.engine.tools.jobs import (
    Fact,
    Job,
    register_facts,
    register_pack_jobs,
    register_subject_maker,
)
from app.engine.tools.receivers import Receiver, register_receivers
from app.engine.tools.registry import Action, Tool, register_actions, register_tools
from app.extensions import db
from app.models.company import CompanyPack
from app.models.history import Event
from app.services.company.team_health import HealthReader, register_health


@dataclass(frozen=True)
class Pack:
    key: str
    version: int
    blueprints: tuple[Blueprint, ...] = ()
    key_numbers: tuple[KeyNumber, ...] = ()
    # Record types whose extra fields a template may define
    record_types: tuple[str, ...] = ()
    # Events an employee may react to
    event_types: tuple[str, ...] = ()
    # Code the dispatcher runs for an event, for example to notice that stock runs low
    event_handlers: Mapping[str, Callable[[Event], None]] = field(default_factory=dict)
    task_kinds: tuple[TaskKind, ...] = ()
    # Where the results of abilities go, for each kind of record of this pack (D174)
    receivers: tuple[Receiver, ...] = ()
    # What a pack shows with the work of a person (S32-04)
    work_ticks: tuple[Callable[[uuid.UUID, uuid.UUID, dict[str, bool], int], bool], ...] = ()
    work_views: tuple[Callable[[uuid.UUID, uuid.UUID], dict[str, Any] | None], ...] = ()
    tools: tuple[Tool, ...] = ()
    actions: tuple[Action, ...] = ()
    insights: tuple[Insight, ...] = ()
    looks: tuple[Look, ...] = ()
    urgent: tuple[Urgent, ...] = ()
    # What the owner may write down in a sentence (sprint 11)
    write_kinds: tuple[WriteKind, ...] = ()
    # Yes-or-no facts about a company's records, for the first steps (sprint 12):
    # "priced" (something has a price) and "sold" (something was sold)
    facts: Mapping[str, Callable[[uuid.UUID], bool]] = field(default_factory=dict)
    # Plain code the tick runs for each company that uses the pack, with the company's own day
    # (sprint 20). It runs every minute, so it must be cheap and safe to run again: it looks
    # for what is due, and does nothing when nothing is
    daily: tuple[Callable[[uuid.UUID, date], object], ...] = ()
    # What a workflow may ask of the pack (S36-05): machine jobs, readers of facts for conditions,
    # and makers of subjects for child runs, each by its key
    jobs: tuple[Job, ...] = ()
    fact_readers: Mapping[str, Callable[..., dict[str, Fact]]] = field(default_factory=dict)
    subject_makers: Mapping[str, Callable[..., dict[str, str]]] = field(default_factory=dict)
    # Tables that a question about the numbers may be asked about (sprint 44)
    datasets: tuple[Dataset, ...] = ()
    # Readers of the health of each team, for the weekly look (S45-03)
    health: tuple[HealthReader, ...] = ()


_packs: dict[str, Pack] = {}


def pack_fact(company_id: uuid.UUID, name: str) -> bool:
    """True when a pack that the company uses says so. No such pack: False."""
    return any(
        _packs[key].facts[name](company_id)
        for key in enabled_packs(company_id)
        if key in _packs and name in _packs[key].facts
    )


def register_pack(pack: Pack) -> None:
    _packs[pack.key] = pack
    register_key_numbers(*pack.key_numbers)
    register_task_kinds(*pack.task_kinds)
    register_receivers(*pack.receivers)
    register_work_views(*pack.work_views)
    register_work_ticks(*pack.work_ticks)
    register_tools(*pack.tools)
    register_actions(*pack.actions)
    register_insights(*pack.insights)
    register_looks(*pack.looks)
    register_urgent(*pack.urgent)
    register_write_kinds(*pack.write_kinds)
    register_pack_jobs(pack.key, pack.jobs)
    register_datasets(*pack.datasets)
    register_health(*pack.health, pack=pack.key)
    for key, reader in pack.fact_readers.items():
        register_facts(key, reader)
    for key, maker in pack.subject_makers.items():
        register_subject_maker(key, maker)


def registered_packs() -> dict[str, Pack]:
    return dict(_packs)


def enabled_packs(company_id: uuid.UUID) -> list[str]:
    """Keys of the packs a company uses."""
    return list(
        db.session.scalars(
            select(CompanyPack.pack_key)
            .where(CompanyPack.company_id == company_id, CompanyPack.enabled)
            .order_by(CompanyPack.pack_key)
        )
    )


def pack_required(key: str):
    """Answer 404 when the company does not use the pack. Goes under @company_access."""

    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            if key not in enabled_packs(g.company_id):
                raise NotFoundError("This company does not use this feature.", code="pack_not_used")
            return view(*args, **kwargs)

        return wrapper

    return decorator
