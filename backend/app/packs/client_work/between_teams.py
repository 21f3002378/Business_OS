"""Work between teams (S45-12, D278): who asked for an internal order, and for which team.

Nothing new is stored. Who asked is read from the run chain every time: the run about the order
remembers the part of the parent run that called it (``part_id``), that part belongs to the
parent's leader, and the leader is a member of a department. An order whose run the owner
started is asked by the owner. A chain that cannot be read is "asked by another team". No amount
is read here: the rows are for the rooms of the office."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date

from app.core.scope import scoped
from app.extensions import db
from app.models.org import Department, Member
from app.models.work import Task, WorkflowRun
from app.packs.client_work.enquiries import progress_of
from app.packs.client_work.models import Enquiry
from app.services.work import tasks

# The rooms show a short list; a room's list is found among the newest READ orders
LONGEST = 50
READ = 500
ABOUT = "enquiry_id"


@dataclass(frozen=True)
class Who:
    """A member and the department they work in, as far as it is known."""

    member_id: uuid.UUID | None = None
    name: str | None = None
    title: str | None = None
    team_id: uuid.UUID | None = None
    team: str | None = None


@dataclass(frozen=True)
class Between:
    enquiry_id: uuid.UUID
    title: str
    # The stage words of the order card (see ``enquiries.progress_of``)
    stage: str
    asked_on: date
    # The leader of the run about the order, and their department
    for_team: Who
    # The leader of the run that asked, and their department; empty when not known
    asked_by: Who
    by_owner: bool = False

    @property
    def known(self) -> bool:
        return self.by_owner or self.asked_by.member_id is not None


def between_teams(company_id: uuid.UUID, department_id: uuid.UUID | None = None) -> list[Between]:
    """The internal orders, the newest first; with a department only those asked of it or by it."""
    query = (
        scoped(Enquiry, company_id)
        .where(Enquiry.internal.is_(True))
        .order_by(Enquiry.created_at.desc(), Enquiry.id)
    )
    found = list(db.session.scalars(query.limit(READ if department_id else LONGEST)))
    rows = list(rows_for(company_id, found).values())
    if department_id is not None:
        rows = [
            row for row in rows if department_id in (row.for_team.team_id, row.asked_by.team_id)
        ]
    return rows[:LONGEST]


def rows_for(company_id: uuid.UUID, enquiries: list[Enquiry]) -> dict[uuid.UUID, Between]:
    """One row for each internal order among ``enquiries``, by its id, in the same order."""
    own = [each for each in enquiries if each.internal]
    if not own:
        return {}
    leads = _first_and_last_leads(company_id, [each.id for each in own])
    runs = _by_id(company_id, WorkflowRun, {first.workflow_run_id for first, _ in leads.values()})
    parts = _by_id(company_id, Task, {run.part_id for run in runs.values() if run.part_id})
    askers = _by_id(company_id, Task, {part.parent_id for part in parts.values() if part.parent_id})
    members = {each.id: each for each in db.session.scalars(scoped(Member, company_id))}
    teams = {each.id: each.name for each in db.session.scalars(scoped(Department, company_id))}

    def who(member_id: uuid.UUID | None) -> Who:
        member = members.get(member_id) if member_id else None
        if member is None:
            return Who()
        return Who(
            member.id,
            member.display_name,
            member.title,
            member.department_id,
            teams.get(member.department_id) if member.department_id else None,
        )

    progress = progress_of(company_id, own)
    out: dict[uuid.UUID, Between] = {}
    for enquiry in own:
        first, last = leads.get(enquiry.id, (None, None))
        asked_by, by_owner = Who(), False
        if first is not None:
            run = runs.get(first.workflow_run_id)
            part = parts.get(run.part_id) if run and run.part_id else None
            asker = askers.get(part.parent_id) if part and part.parent_id else None
            if asker is not None:
                asked_by = who(asker.assignee_id)
            elif run is not None and run.part_id is None:
                # Not called by another run: the owner's press started it
                by_owner = first.created_by_kind == "user"
        out[enquiry.id] = Between(
            enquiry_id=enquiry.id,
            title=enquiry.text,
            stage=_stage(progress[enquiry.id].stage, last),
            asked_on=enquiry.received_on,
            for_team=who(first.assignee_id) if first else Who(),
            asked_by=asked_by,
            by_owner=by_owner,
        )
    return out


def _stage(card: str, last: Task | None) -> str:
    """An internal order gets no quote, so the card's stage stays "new": the newest run about it
    says how far the work is, in the same words."""
    if last is None:
        return card
    if last.status in ("needs_help", "failed"):
        return "needs_help"
    return "finished" if last.status in tasks.FINISHED else "job"


def _first_and_last_leads(
    company_id: uuid.UUID, ids: list[uuid.UUID]
) -> dict[uuid.UUID, tuple[Task, Task]]:
    """The leaders' tasks of the runs about each order: the first (the one that was asked for)
    and the newest (a later round)."""
    about = Task.input[ABOUT].astext
    query = (
        scoped(Task, company_id)
        .where(
            Task.parent_id.is_(None),
            Task.workflow_run_id.is_not(None),
            about.in_([str(each) for each in ids]),
        )
        .order_by(Task.created_at, Task.id)
    )
    leads: dict[uuid.UUID, tuple[Task, Task]] = {}
    for task in db.session.scalars(query):
        key = uuid.UUID(task.input[ABOUT])
        first = leads[key][0] if key in leads else task
        leads[key] = (first, task)
    return leads


def _by_id(company_id: uuid.UUID, model: type, ids: set) -> dict:
    wanted = {each for each in ids if each is not None}
    if not wanted:
        return {}
    query = scoped(model, company_id).where(model.id.in_(wanted))
    return {row.id: row for row in db.session.scalars(query)}
