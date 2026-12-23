"""Workflow files (``catalog/workflows/*.json``), and copying one into a new company.

A company template names the workflows its people can do.
"""

from __future__ import annotations

import uuid
from functools import lru_cache
from pathlib import Path

from flask import current_app

from app.core.history import Actor, audit, emit_event
from app.core.task_kinds import get_task_kind
from app.core.transaction import transaction
from app.engine.catalog.workflow_doc import CallStep, JobStep, WorkflowDoc
from app.engine.dispatcher import next_due
from app.engine.packs import registered_packs
from app.engine.tools.jobs import facts_keys, job_keys, maker_keys
from app.engine.workflows import members_by_role, missing_roles
from app.extensions import db
from app.models.company import Company
from app.models.work import Trigger, Workflow
from app.services.company.specs import get_job
from app.services.company.templates import CompanyTemplate
from app.services.work.tasks import now_utc


class WorkflowError(ValueError):
    """A workflow file is broken. Raised when it is loaded; the tests load every one."""


def load_workflows(directory: str | Path) -> dict[str, WorkflowDoc]:
    """Read every ``*.json`` workflow and check that the events and work it names exist."""
    found = {}
    for path in sorted(Path(directory).glob("*.json")):
        try:
            doc = WorkflowDoc.model_validate_json(path.read_text(encoding="utf-8"))
        except ValueError as error:
            raise WorkflowError(f"{path.name} is not a valid workflow: {error}") from error
        if doc.key != path.stem:
            raise WorkflowError(f"{path.name}: the key {doc.key!r} must match the file name")
        unknown = _unknown(doc)
        if unknown:
            raise WorkflowError(f"{path.name}: unknown {', '.join(unknown)}")
        found[doc.key] = doc
    _check_calls(found)
    return found


def _unknown(doc: WorkflowDoc) -> list[str]:
    """The events, machine jobs, facts readers, subject makers and kinds of work a workflow names
    and nothing has registered."""
    events = {event for pack in registered_packs().values() for event in pack.event_types}
    unknown = [f"event {w.event_type!r}" for w in doc.starts_when if w.event_type not in events]
    unknown += _unregistered(doc)
    unknown += [
        f"work {job.task_type!r}"
        for job in (doc.lead, *doc.work_steps)
        if get_task_kind(job.task_type) is None
    ]
    return unknown


def check_workflow(doc: WorkflowDoc, known: dict[str, WorkflowDoc] | None = None) -> None:
    """The checks of the loader for one document (S47-04): a company's own version is checked
    like a file. ``known`` are the other workflows (the files by default); a call must name one
    of them, and never come back to this one. Raises WorkflowError with a sentence."""
    unknown = _unknown(doc)
    if unknown:
        raise WorkflowError(f"{doc.key}: unknown {', '.join(unknown)}")
    others = dict(known if known is not None else files())
    _check_calls(others | {doc.key: doc})


def files() -> dict[str, WorkflowDoc]:
    """Every workflow file, read once."""
    return _cached_workflows(current_app.config["WORKFLOWS_DATA_DIR"])


def _unregistered(doc: WorkflowDoc) -> list[str]:
    """What a step or the facts name, and no pack has registered."""
    missing = []
    if doc.facts_from and doc.facts_from not in facts_keys():
        missing.append(f"facts reader {doc.facts_from!r}")
    for step in doc.steps:
        if isinstance(step, JobStep) and step.job not in job_keys():
            missing.append(f"job {step.job!r}")
        if (
            isinstance(step, CallStep)
            and step.subject != "same"
            and step.subject not in maker_keys()
        ):
            missing.append(f"subject maker {step.subject!r}")
    return missing


def _check_calls(found: dict[str, WorkflowDoc]) -> None:
    """A workflow does not call a workflow that does not exist, nor itself through another."""
    calls = {
        key: {step.workflow for step in doc.steps if isinstance(step, CallStep)}
        for key, doc in found.items()
    }
    for key, called in calls.items():
        for other in called - found.keys():
            raise WorkflowError(f"{key}.json: it calls {other!r}, and there is no such workflow")

    for key in calls:
        path, stack = set(), [key]
        while stack:
            for nxt in calls.get(stack.pop(), ()):
                if nxt == key:
                    raise WorkflowError(f"{key}.json: it calls itself through other workflows")
                if nxt not in path:
                    path.add(nxt)
                    stack.append(nxt)


_cached_workflows = lru_cache(maxsize=4)(load_workflows)


def workflows_of(template: CompanyTemplate, *, need_all: bool = True) -> list[WorkflowDoc]:
    """The template's workflows, checked against the people it has. With ``need_all=False`` a post
    that is not there is allowed: the process waits for it (D124)."""
    known = _cached_workflows(current_app.config["WORKFLOWS_DATA_DIR"])
    members = {member.key: member for member in template.members}
    found = []
    for key in template.workflows:
        doc = known.get(key)
        if doc is None:
            raise WorkflowError(f"{template.key}: there is no workflow file for {key!r}")
        for job in (doc.lead, *doc.work_steps):
            member = members.get(job.role)
            if member is None or member.role is None:
                if not need_all or getattr(job, "optional", False):
                    continue
                raise WorkflowError(f"{key}: nobody in {template.key} works as {job.role!r}")
            kind = get_task_kind(job.task_type)
            built_in = kind is not None and kind.built_in is not None
            if not built_in and get_job(member.role, member.also).task_type(job.task_type) is None:
                raise WorkflowError(f"{key}: {job.role!r} does not do {job.task_type!r}")
        found.append(doc)
    return found


def install_workflow(company: Company, doc: WorkflowDoc, *, actor: Actor, data_origin: str) -> None:
    """Copy a workflow into a company, with the rules that start it."""
    with transaction():
        members = members_by_role(company.id)
        lead = members.get(doc.lead.role)
        # Waiting for a post that nobody holds yet: installed, but off (D124)
        ready = not missing_roles(doc, members)
        row = Workflow(
            id=uuid.uuid4(),
            company_id=company.id,
            key=doc.key,
            version=doc.version,
            definition=doc.model_dump(mode="json"),
            enabled=ready,
            data_origin=data_origin,
        )
        db.session.add(row)
        for rule in doc.starts_when:
            target = {
                "workflow": doc.key,
                "member_id": str(lead.id) if lead else None,
                "label": rule.label,
            }
            if rule.once_per:
                target["once_per"] = rule.once_per
            db.session.add(
                Trigger(
                    company_id=company.id,
                    key=f"{doc.key}.{rule.key}",
                    kind="event",
                    event_type=rule.event_type,
                    filter=rule.filter,
                    action="start_playbook",
                    target=target,
                    enabled=ready,
                    data_origin=data_origin,
                )
            )
        for clock in doc.schedules:
            # By the clock (S45-02, D271): the dispatcher's schedule.due starts the workflow
            db.session.add(
                Trigger(
                    company_id=company.id,
                    key=f"{doc.key}.{clock.key}",
                    kind="schedule",
                    cron=clock.cron,
                    next_run_at=next_due(clock.cron, company.timezone, now_utc()),
                    action="start_playbook",
                    target={
                        "workflow": doc.key,
                        "member_id": str(lead.id) if lead else None,
                        "label": clock.label,
                    },
                    enabled=ready,
                    data_origin=data_origin,
                )
            )
        details = {"workflow": doc.key, "version": doc.version}
        audit(
            company.id,
            "workflow.installed",
            actor=actor,
            target_type="workflow",
            target_id=row.id,
            details=details,
        )
        emit_event(company.id, "workflow.installed", details)
