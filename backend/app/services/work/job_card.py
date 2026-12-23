"""The job card: the owner changes what an AI employee does, in words (S16-10).

Only three things can be changed: the "what I do" line, the duties, and the owner's own "do
not" lines. Tools, kinds of work, schedules, rules and the limits of the company stay. A change
is a new version of the job description; the one before is kept, so it can be undone."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from sqlalchemy import select

from app.core.errors import NotFoundError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.scope import scoped
from app.core.transaction import transaction
from app.engine.catalog.employee_spec import EmployeeSpecDoc
from app.extensions import db
from app.models.org import Member
from app.models.workforce import EmployeeSpec
from app.services.accounts.profile import get_member
from app.services.company.companies import get_company
from app.services.company.specs import install_spec, job_named, with_limits
from app.workforce.talk_plain import tokens, words

MOST_DUTIES = 15
MOST_OWN_LIMITS = 10
LONGEST_LINE = 300
WARNING = "Only you approve and pay. The employee will still ask you first."
OWNER = "owner:"


@dataclass(frozen=True)
class JobCard:
    mission: str
    duties: list[str]
    locked_limits: list[str]
    own_limits: list[str]
    may_use: list[str]
    changed_by_owner: bool
    can_undo: bool
    warnings: list[str] = field(default_factory=list)


def _current(company_id: uuid.UUID, member: Member) -> EmployeeSpec:
    row = db.session.scalar(
        scoped(EmployeeSpec, company_id).where(EmployeeSpec.id == member.current_spec_id)
    )
    if member.kind != "ai" or row is None:
        raise NotFoundError("This employee has no job card.", code="job_card_not_found")
    return row


def _locked(company_id: uuid.UUID, doc: EmployeeSpecDoc) -> list[str]:
    """What the app set: the role file's own limits and the hard limits of the company. For an
    own post: our fixed lines, the owner's "never" lines and the company's limits (S47-08)."""
    return with_limits(
        job_named(company_id, doc.role, _own_version(doc)), get_company(company_id)
    ).out_of_scope


def _own_version(doc: EmployeeSpecDoc) -> int | None:
    """An own post's job description carries the version of its design."""
    from app.services.company.own_posts import OWN

    return doc.version if doc.role.startswith(OWN) else None


def _before(company_id: uuid.UUID, row: EmployeeSpec) -> EmployeeSpec | None:
    return db.session.scalar(
        scoped(EmployeeSpec, company_id).where(
            EmployeeSpec.member_id == row.member_id, EmployeeSpec.version == row.version - 1
        )
    )


def card_of(company_id: uuid.UUID, member_id: uuid.UUID, warnings=()) -> JobCard:
    member = get_member(company_id, member_id)
    row = _current(company_id, member)
    doc = EmployeeSpecDoc.model_validate(row.spec)
    locked = _locked(company_id, doc)
    before = _before(company_id, row)
    return JobCard(
        mission=doc.mission,
        duties=list(doc.responsibilities),
        locked_limits=locked,
        own_limits=[line for line in doc.out_of_scope if line not in locked],
        may_use=[task.title for task in doc.task_types],
        changed_by_owner=row.created_by.startswith(OWNER),
        can_undo=row.created_by.startswith(OWNER) and before is not None,
        warnings=list(warnings),
    )


def _lines(found: list[str], *, what: str, most: int, least: int) -> list[str]:
    lines = [" ".join(line.split()) for line in found if line.strip()]
    if not least <= len(lines) <= most:
        how = f"{least} to {most}" if least else f"at most {most}"
        raise ValidationFailedError(
            f"Write {how} lines of {what}.",
            fields=[{"field": what, "message": how}],
        )
    if any(len(line) > LONGEST_LINE for line in lines):
        raise ValidationFailedError(
            f"A line of {what} has at most {LONGEST_LINE} letters.",
            fields=[{"field": what, "message": "Too long"}],
        )
    return list(dict.fromkeys(lines))


def _warnings(lines: list[str]) -> list[str]:
    risky = set(words()["money_actions"])
    return [WARNING] if any(risky & set(tokens(line)) for line in lines) else []


def _new_version(
    company_id: uuid.UUID,
    member: Member,
    row: EmployeeSpec,
    doc: EmployeeSpecDoc,
    *,
    by: str,
    action: str,
    actor: Actor,
    details: dict,
) -> EmployeeSpec:
    company = get_company(company_id)
    made = install_spec(
        company,
        member,
        doc,
        actor=actor,
        data_origin=row.data_origin,
        created_by=by,
        keep_triggers=True,
    )
    # Probation or a pause goes on as it was
    made.status = row.status if row.status != "retired" else made.status
    made.probation_report = row.probation_report
    audit(
        company_id,
        action,
        actor=actor,
        target_type="member",
        target_id=member.id,
        details={"member_id": member.id, "version": made.version} | details,
    )
    emit_event(company_id, action, {"member_id": member.id, "version": made.version})
    return made


def change_card(
    company_id: uuid.UUID,
    member_id: uuid.UUID,
    *,
    mission: str,
    duties: list[str],
    own_limits: list[str],
    actor: Actor,
) -> JobCard:
    mission = " ".join(mission.split())
    if not mission or len(mission) > LONGEST_LINE:
        raise ValidationFailedError(
            "Write in one sentence what this employee does.",
            fields=[{"field": "mission", "message": "1 to 300 letters"}],
        )
    duties = _lines(duties, what="duties", most=MOST_DUTIES, least=1)
    own = _lines(own_limits, what="own limits", most=MOST_OWN_LIMITS, least=0)
    with transaction():
        member = _locked_member(company_id, member_id)
        row = _current(company_id, member)
        doc = EmployeeSpecDoc.model_validate(row.spec)
        locked = _locked(company_id, doc)
        new = doc.model_copy(
            update={
                "mission": mission,
                "responsibilities": duties,
                # What the app set always comes back
                "out_of_scope": list(dict.fromkeys([*locked, *own])),
            }
        )
        _new_version(
            company_id,
            member,
            row,
            new,
            by=f"{OWNER}{actor.id}",
            action="employee.job_card_changed",
            actor=actor,
            details={
                "before": {"mission": doc.mission, "duties": doc.responsibilities},
                "after": {"mission": mission, "duties": duties},
            },
        )
    return card_of(company_id, member_id, _warnings([mission, *duties, *own]))


def undo(company_id: uuid.UUID, member_id: uuid.UUID, *, actor: Actor) -> JobCard:
    """The version before comes back, as a new version. Only after a change by the owner."""
    with transaction():
        member = _locked_member(company_id, member_id)
        row = _current(company_id, member)
        before = _before(company_id, row)
        if not row.created_by.startswith(OWNER) or before is None:
            raise ValidationFailedError(
                "There is no change of yours to undo.", code="nothing_to_undo"
            )
        _new_version(
            company_id,
            member,
            row,
            EmployeeSpecDoc.model_validate(before.spec),
            by=before.created_by,
            action="employee.job_card_undone",
            actor=actor,
            details={},
        )
    return card_of(company_id, member_id)


def back_to_default(company_id: uuid.UUID, member_id: uuid.UUID, *, actor: Actor) -> JobCard:
    """The first job of the role, with the limits of the company."""
    with transaction():
        member = _locked_member(company_id, member_id)
        row = _current(company_id, member)
        doc = EmployeeSpecDoc.model_validate(row.spec)
        # An own post goes back to the job of its version in use (S47-08)
        fresh = job_named(company_id, doc.role).model_copy(
            update={
                "tools": doc.tools,
                "task_types": doc.task_types,
                "schedules": doc.schedules,
                "event_subscriptions": doc.event_subscriptions,
                "limits": doc.limits,
            }
        )
        _new_version(
            company_id,
            member,
            row,
            with_limits(fresh, get_company(company_id)),
            by=f"{OWNER}{actor.id}",
            action="employee.job_card_default",
            actor=actor,
            details={},
        )
    return card_of(company_id, member_id)


def _locked_member(company_id: uuid.UUID, member_id: uuid.UUID) -> Member:
    get_member(company_id, member_id)
    return db.session.scalars(
        select(Member)
        .where(Member.id == member_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one()
