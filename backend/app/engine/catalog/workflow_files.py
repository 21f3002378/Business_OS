"""Playbook files (``catalog/workflows/*.json``), and copying one into a new company.

A company template names the playbooks its people can do.
"""

from __future__ import annotations

import uuid
from functools import lru_cache
from pathlib import Path

from flask import current_app

from app.core.history import Actor, audit, emit_event
from app.core.task_kinds import get_task_kind
from app.core.transaction import transaction
from app.engine.catalog.workflow_doc import PlaybookDoc
from app.engine.packs import registered_packs
from app.engine.workflows import members_by_role, missing_roles
from app.extensions import db
from app.models.company import Company
from app.models.work import Playbook, Trigger
from app.services.company.specs import get_job
from app.services.company.templates import CompanyTemplate


class PlaybookError(ValueError):
    """A playbook file is broken. Raised when it is loaded; the tests load every one."""


def load_playbooks(directory: str | Path) -> dict[str, PlaybookDoc]:
    """Read every ``*.json`` playbook and check that the events and work it names exist."""
    events = {event for pack in registered_packs().values() for event in pack.event_types}
    found = {}
    for path in sorted(Path(directory).glob("*.json")):
        try:
            doc = PlaybookDoc.model_validate_json(path.read_text(encoding="utf-8"))
        except ValueError as error:
            raise PlaybookError(f"{path.name} is not a valid playbook: {error}") from error
        if doc.key != path.stem:
            raise PlaybookError(f"{path.name}: the key {doc.key!r} must match the file name")
        unknown = [f"event {w.event_type!r}" for w in doc.starts_when if w.event_type not in events]
        unknown += [
            f"work {job.task_type!r}"
            for job in (doc.lead, *doc.steps)
            if get_task_kind(job.task_type) is None
        ]
        if unknown:
            raise PlaybookError(f"{path.name}: unknown {', '.join(unknown)}")
        found[doc.key] = doc
    return found


_cached_playbooks = lru_cache(maxsize=4)(load_playbooks)


def playbooks_of(template: CompanyTemplate, *, need_all: bool = True) -> list[PlaybookDoc]:
    """The template's playbooks, checked against the people it has. With ``need_all=False`` a post
    that is not there is allowed: the process waits for it (D124)."""
    known = _cached_playbooks(current_app.config["PLAYBOOKS_DATA_DIR"])
    members = {member.key: member for member in template.members}
    found = []
    for key in template.playbooks:
        doc = known.get(key)
        if doc is None:
            raise PlaybookError(f"{template.key}: there is no playbook file for {key!r}")
        for job in (doc.lead, *doc.steps):
            member = members.get(job.role)
            if member is None or member.role is None:
                if not need_all:
                    continue
                raise PlaybookError(f"{key}: nobody in {template.key} works as {job.role!r}")
            if get_job(member.role, member.also).task_type(job.task_type) is None:
                raise PlaybookError(f"{key}: {job.role!r} does not do {job.task_type!r}")
        found.append(doc)
    return found


def install_playbook(company: Company, doc: PlaybookDoc, *, actor: Actor, data_origin: str) -> None:
    """Copy a playbook into a company, with the rules that start it."""
    with transaction():
        members = members_by_role(company.id)
        lead = members.get(doc.lead.role)
        # Waiting for a post that nobody holds yet: installed, but off (D124)
        ready = not missing_roles(doc, members)
        row = Playbook(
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
                "playbook": doc.key,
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
        details = {"playbook": doc.key, "version": doc.version}
        audit(
            company.id,
            "playbook.installed",
            actor=actor,
            target_type="playbook",
            target_id=row.id,
            details=details,
        )
        emit_event(company.id, "playbook.installed", details)
