"""Job descriptions of AI employees: the role files, and giving one to a member.

A role is configuration (``catalog/agents/*.json``), never code. It is copied into a company
when the company is created, so a later change of the file never alters an employee that
already works (design-v3 sections 3 and 5).
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from functools import lru_cache
from pathlib import Path
from typing import Any

from flask import current_app

from app.core.history import Actor, audit, emit_event
from app.core.scope import scoped
from app.core.task_kinds import get_task_kind
from app.core.transaction import transaction
from app.engine.catalog.employee_spec import EmployeeSpecDoc
from app.engine.dispatcher import install_triggers
from app.engine.packs import registered_packs
from app.engine.tools.registry import get_action, get_tool
from app.extensions import db
from app.models.company import Company
from app.models.org import Member
from app.models.workforce import EmployeeSpec


class RoleError(ValueError):
    """A role file is broken. Raised when it is loaded; the tests load every one."""


def load_roles(directory: str | Path) -> dict[str, EmployeeSpecDoc]:
    """Read every ``*.json`` role and check that everything it names exists."""
    roles = {}
    for path in sorted(Path(directory).glob("*.json")):
        try:
            role = EmployeeSpecDoc.model_validate_json(path.read_text(encoding="utf-8"))
        except ValueError as error:
            raise RoleError(f"{path.name} is not a valid role: {error}") from error
        if role.role != path.stem:
            raise RoleError(f"{path.name}: the role {role.role!r} must match the file name")
        check_names(role)
        roles[role.role] = role
    return roles


def check_names(spec: EmployeeSpecDoc) -> None:
    """Tools, events and kinds of work are registered by the core and the packs."""
    events = {event for pack in registered_packs().values() for event in pack.event_types}
    unknown = [
        f"tool {name!r}"
        for name in spec.tools
        if get_tool(name) is None and get_action(name) is None
    ]
    unknown += [f"work {t.key!r}" for t in spec.task_types if get_task_kind(t.key) is None]
    wrong = [
        f"{t.key}: {problem}"
        for t in spec.task_types
        if (problem := _settings_problem(t)) is not None
    ]
    if wrong:
        raise RoleError(f"{spec.role}: wrong settings of {'; '.join(wrong)}")
    unknown += [
        f"event {rule.event_type!r}"
        for rule in spec.event_subscriptions
        if rule.event_type not in events
    ]
    if unknown:
        raise RoleError(f"{spec.role}: unknown {', '.join(unknown)}")


def _settings_problem(work) -> str | None:
    """Work made of an ability brings its settings, and they must fit it (D174)."""
    from app.engine.abilities import check_work, is_ability_work

    if not is_ability_work(work.key):
        return "only work made of an ability has settings" if work.settings is not None else None
    return check_work(work)


_cached_roles = lru_cache(maxsize=4)(load_roles)


def get_role(key: str) -> EmployeeSpecDoc:
    role = _cached_roles(current_app.config["ROLES_DATA_DIR"]).get(key)
    if role is None:
        raise RoleError(f"there is no role file for {key!r}")
    return role


def get_job(role: str, also: Sequence[str] = ()) -> EmployeeSpecDoc:
    """One job description out of one or more role files. The first one says who this is; the
    others add what they do, so that not every mixture needs a file of its own."""
    job = get_role(role)
    for key in also:
        more = get_role(key)
        added = {
            name: [*getattr(job, name), *getattr(more, name)]
            for name in ("responsibilities", "out_of_scope", "tools", "task_types")
        }
        started = {
            name: [*getattr(job, name), *getattr(more, name)]
            for name in ("schedules", "event_subscriptions")
        }
        added["tools"] = list(dict.fromkeys(added["tools"]))
        # Through the checks again: two files may use the same key
        job = EmployeeSpecDoc.model_validate(job.model_dump() | _plain(added | started))
    return job


def _plain(fields: dict[str, list]) -> dict[str, list]:
    return {
        name: [each if isinstance(each, str) else each.model_dump() for each in values]
        for name, values in fields.items()
    }


def job_named(company_id: uuid.UUID, role: str, version: int | None = None) -> EmployeeSpecDoc:
    """The job a role starts from: its role file, or for the owner's own post (S47-08) the job
    description of a version of its design (the one in use when none is given)."""
    from app.services.company import own_posts

    if role.startswith(own_posts.OWN):
        return own_posts.job_in_use(company_id, role, version)
    return get_job(role)


def job_for_member(member: Member) -> EmployeeSpecDoc:
    """The job of a member's post, by its post key: a role file or an own post's version in use.
    Every place that read ``get_job(member.role_key)`` reads this (S47-08)."""
    return job_named(member.company_id, member.role_key or "")


def with_limits(spec: EmployeeSpecDoc, company: Company) -> EmployeeSpecDoc:
    """What nobody in this company may do is in every job description (decision D63)."""
    limits = company.settings.get("limits", [])
    lines = [line for limit in limits for line in limit["for_jobs"]]
    return spec.model_copy(
        update={"out_of_scope": list(dict.fromkeys([*spec.out_of_scope, *lines]))}
    )


def install_spec(
    company: Company,
    member: Member,
    spec: EmployeeSpecDoc,
    *,
    actor: Actor,
    data_origin: str,
    created_by: str | None = None,
    probation_report: dict[str, Any] | None = None,
    keep_triggers: bool = False,
) -> EmployeeSpec:
    """Give a member a job description, with its schedules and event rules.

    The hard limits of the company always become part of it. An earlier job description is
    kept, but no longer used; its schedules have to be gone already. With a
    ``probation_report`` it is the one of a new employee on probation. With ``keep_triggers`` the
    schedules and rules are not touched (the owner changed only the words)."""
    spec = with_limits(spec, company)
    with transaction():
        before = db.session.scalars(
            scoped(EmployeeSpec, company.id)
            .where(EmployeeSpec.member_id == member.id)
            .order_by(EmployeeSpec.version.desc())
        ).first()
        if before:
            before.status = "retired"
        row = EmployeeSpec(
            id=uuid.uuid4(),
            company_id=company.id,
            member_id=member.id,
            version=before.version + 1 if before else 1,
            spec=spec.model_dump(mode="json"),
            status="probation" if probation_report else "active",
            created_by=created_by or f"role:{spec.role}:{spec.version}",
            probation_report=probation_report,
            data_origin=data_origin,
        )
        db.session.add(row)
        db.session.flush()
        member.current_spec_id = row.id
        if not keep_triggers:
            install_triggers(company, member.id, spec, data_origin=data_origin)
            # A job that reads into the company's own form brings the first copy of it
            from app.services.records import forms

            forms.ensure_for_spec(company, spec, data_origin=data_origin)
        details = {"member_id": member.id, "role": spec.role, "version": row.version}
        audit(
            company.id,
            "employee.spec_installed",
            actor=actor,
            target_type="member",
            target_id=member.id,
            details=details,
        )
        emit_event(company.id, "employee.spec_installed", details)
    return row
