"""Machine work, and what a workflow may ask of a pack (S36-05).

The engine never imports a pack. A pack registers what it can do, as it registers receivers:

- a **job**: machine work with no AI (cut, render, transcribe). It runs on a worker, on the queue it
  names, for a company that uses the job's pack;
- a **reader of facts**: gives a workflow's conditions their facts, as simple values;
- a **maker of subjects**: makes the subject of a child run, for example a new internal order.

The company always comes from the task, never from a model.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

Fact = bool | int | str | list[str]


class JobFailed(Exception):
    """A job could not do its work. The message is a plain sentence for the leader's card."""


@dataclass(frozen=True)
class Job:
    key: str
    # The queue of the worker that runs it: "background", or "media" for media work
    queue: str
    # run(company_id, task_id, settings) -> the result, a dict
    run: Callable[[uuid.UUID, uuid.UUID, Mapping[str, Any]], dict[str, Any]]
    # What the machine must be able to do (used from sprint 37)
    needs: tuple[str, ...] = ()
    # The pack that has to be switched on in the company; none: any company
    pack: str | None = None


_jobs: dict[str, Job] = {}
# reader(company_id, subject) -> facts
_facts: dict[str, Callable[[uuid.UUID, Mapping[str, str]], dict[str, Fact]]] = {}
# maker(company_id, settings, parent_subject) -> the subject of the child run: {"enquiry_id": "..."}
_makers: dict[str, Callable[[uuid.UUID, Mapping[str, Any], Mapping[str, str]], dict[str, str]]] = {}


def known_queues() -> set[str]:
    from app.config import CELERY_QUEUES

    return {queue.name for queue in CELERY_QUEUES}


def register_job(
    key: str,
    *,
    queue: str,
    run: Callable[..., dict[str, Any]],
    needs: tuple[str, ...] = (),
    pack: str | None = None,
) -> Job:
    if queue not in known_queues():
        raise ValueError(f"The job {key!r} names a queue that does not exist: {queue!r}.")
    job = Job(key, queue, run, tuple(needs), pack)
    if key in _jobs and _jobs[key] != job:
        raise ValueError(f"Two different jobs are called {key!r}.")
    _jobs[key] = job
    return job


def register_facts(key: str, reader: Callable[..., dict[str, Fact]]) -> None:
    _facts[key] = reader


def register_subject_maker(key: str, maker: Callable[..., dict[str, str]]) -> None:
    _makers[key] = maker


def register_pack_jobs(pack_key: str, jobs: tuple[Job, ...]) -> None:
    for each in jobs:
        register_job(
            each.key, queue=each.queue, run=each.run, needs=each.needs, pack=each.pack or pack_key
        )


def get_job(key: str) -> Job | None:
    return _jobs.get(key)


def job_keys() -> set[str]:
    return set(_jobs)


def facts_reader(key: str) -> Callable[..., dict[str, Fact]] | None:
    return _facts.get(key)


def facts_keys() -> set[str]:
    return set(_facts)


def subject_maker(key: str) -> Callable[..., dict[str, str]] | None:
    return _makers.get(key)


def maker_keys() -> set[str]:
    return set(_makers)


def may_run(job: Job, company_id: uuid.UUID) -> bool:
    """A job runs only for a company that uses the job's pack."""
    if job.pack is None:
        return True
    from app.engine.packs import enabled_packs

    return job.pack in enabled_packs(company_id)
