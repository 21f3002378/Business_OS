"""Work for people: what I have to do, what I have to check, and the steps (sprint 12)."""

import uuid
from datetime import date, datetime
from typing import Any, Literal

from flask import Blueprint, g, request
from flask_security import auth_required, current_user
from pydantic import BaseModel, ConfigDict, Field
from spectree import Response

from app.api.schemas import ErrorOut
from app.api.spec import spec
from app.core.errors import NotFoundError
from app.core.scope import company_access
from app.core.work_views import set_work_ticks, work_view
from app.services.company import attendance, people_work
from app.services.company.companies import get_company, today_in
from app.services.company.people import get_person

bp = Blueprint("people_work", __name__)
TAGS = ["People work"]
BASE = "/companies/<uuid:company_id>"


class GiveIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    note: str | None = Field(default=None, max_length=1000)


class StepIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note: str | None = Field(default=None, max_length=1000)
    link: str | None = Field(default=None, max_length=500, description="With a hand in")
    hours: float | None = Field(default=None, description="With a hand in: hours spent (optional)")


class NoteOut(BaseModel):
    step: str
    text: str
    at: str


class WorkOut(BaseModel):
    id: uuid.UUID
    title: str
    status: str
    person_id: uuid.UUID
    person_name: str
    created_at: datetime
    notes: list[NoteOut]
    # What this user may do with it now
    may: list[str]
    # Nobody has this post yet: the owner does it now
    by_owner: bool = False
    # The last day, when the work has one; late: it is past and the work is not finished
    due_on: date | None = None
    late: bool = False
    # A piece of a job: the brief, the details and the checklist (S32-04); never an amount
    job: dict[str, Any] | None = None


class TicksIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ticks: dict[str, bool] = Field(max_length=20)


class MyWorkOut(BaseModel):
    person_id: uuid.UUID | None
    mine: list[WorkOut]
    to_check: list[WorkOut]


def _out(item: people_work.WorkItem, user_id: int) -> WorkOut:
    task, person = item.task, item.person
    may: list[str] = []
    due = date.fromisoformat(task.input["due_on"]) if task.input.get("due_on") else None
    for step, (who, starts, _goal) in people_work.RULES.items():
        if task.status not in starts:
            continue
        if who == "person" and people_work.may_do_as_person(task.company_id, user_id, person):
            may.append(step)
        if who == "above" and (
            person.user_id != user_id
            and people_work.is_above(task.company_id, user_id, person)
            or people_work._is_owner(task.company_id, user_id)
        ):
            may.append(step)
    return WorkOut(
        job=work_view(task.company_id, task.id),
        id=task.id,
        title=task.title,
        status=task.status,
        person_id=person.id,
        person_name=person.display_name,
        created_at=task.created_at,
        notes=[
            NoteOut(step=n.get("step", ""), text=n.get("text", ""), at=n.get("at", ""))
            for n in item.notes
            if n.get("text")
        ],
        may=may,
        by_owner=person.user_id is None,
        due_on=due,
        late=bool(
            due
            and task.status not in ("done", "cancelled")
            and due < today_in(get_company(task.company_id))
        ),
    )


@bp.get(f"{BASE}/my-work")
@auth_required()
@company_access(role="staff")
@spec.validate(resp=Response(HTTP_200=MyWorkOut, HTTP_404=ErrorOut), tags=TAGS)
def my_work(company_id):
    """The work given to me, and what people handed in to me to check."""
    me = people_work.member_of(g.company_id, current_user.id)
    mine = people_work.work_of(g.company_id, me.id) if me else []
    return MyWorkOut(
        person_id=me.id if me else None,
        mine=[_out(item, current_user.id) for item in mine],
        to_check=[
            _out(i, current_user.id) for i in people_work.to_check(g.company_id, current_user.id)
        ],
    )


@bp.get(f"{BASE}/people/<uuid:member_id>/work")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=list[WorkOut], HTTP_404=ErrorOut), tags=TAGS)
def work_of_person(company_id, member_id):
    """All the work of one person, for the owner."""
    get_person(g.company_id, member_id)
    return [
        _out(item, current_user.id).model_dump(mode="json")
        for item in people_work.work_of(g.company_id, member_id)
    ]


@bp.post(f"{BASE}/people/<uuid:member_id>/work")
@auth_required()
@company_access(role="staff")
@spec.validate(
    json=GiveIn,
    resp=Response(HTTP_200=WorkOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut, HTTP_409=ErrorOut),
    tags=TAGS,
)
def give(company_id, member_id):
    """Give work to a person. The owner, or somebody above that person."""
    body: GiveIn = request.context.json
    task = people_work.give_work(
        g.company_id, member_id, title=body.title, note=body.note, user_id=current_user.id
    )
    return _out(_item(task), current_user.id)


@bp.post(f"{BASE}/person-work/<uuid:task_id>/<step>")
@auth_required()
@company_access(role="staff")
@spec.validate(
    json=StepIn,
    resp=Response(
        HTTP_200=WorkOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut, HTTP_409=ErrorOut, HTTP_422=ErrorOut
    ),
    tags=TAGS,
)
def step(company_id, task_id, step):
    """start, hand_in, accept, send_back or take_back."""
    body: StepIn = request.context.json
    task = people_work.take_step(
        g.company_id,
        task_id,
        step,
        user_id=current_user.id,
        note=body.note,
        link=body.link,
        hours=body.hours,
    )
    return _out(_item(task), current_user.id)


@bp.put(f"{BASE}/person-work/<uuid:task_id>/ticks")
@auth_required()
@company_access(role="staff")
@spec.validate(
    json=TicksIn,
    resp=Response(HTTP_200=WorkOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut, HTTP_422=ErrorOut),
    tags=TAGS,
)
def put_ticks(company_id, task_id):
    """The person ticks the points of their own list for a piece of a job. Saved at once."""
    from app.services.work import tasks

    if not set_work_ticks(g.company_id, task_id, request.context.json.ticks, current_user.id):
        raise NotFoundError("This work has no list to tick.", code="no_list")
    return _out(_item(tasks.get_task(g.company_id, task_id)), current_user.id)


def _item(task):
    from app.extensions import db
    from app.models.org import Member

    person = db.session.get_one(Member, task.assignee_id)
    return people_work.WorkItem(task, person, list(task.input.get("notes", [])))


# --- Present and absent (S18-07) -------------------------------------------------------------


class DayIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    day: date | None = Field(default=None, description="Default: today")
    kind: Literal["present", "absent", "half_day", "leave"]
    note: str | None = Field(default=None, max_length=200)


class DayOut(BaseModel):
    member_id: uuid.UUID
    name: str
    title: str
    kind: str | None
    note: str
    # This user may set the day of this person
    may_set: bool


class DaysOut(BaseModel):
    day: date
    me: uuid.UUID | None
    people: list[DayOut]


def _days(day: date) -> DaysOut:
    me = people_work.member_of(g.company_id, current_user.id)
    return DaysOut(
        day=day,
        me=me.id if me else None,
        people=[
            DayOut(
                member_id=each.person.id,
                name=each.person.display_name,
                title=each.person.title,
                kind=each.kind,
                note=each.note,
                may_set=people_work.may_do_as_person(g.company_id, current_user.id, each.person)
                or people_work.is_above(g.company_id, current_user.id, each.person),
            )
            for each in attendance.days_of(g.company_id, day)
            if me is not None
            and each.person.id == me.id
            or people_work.is_above(g.company_id, current_user.id, each.person)
        ],
    )


@bp.get(f"{BASE}/attendance")
@auth_required()
@company_access(role="staff")
@spec.validate(resp=Response(HTTP_200=DaysOut, HTTP_404=ErrorOut), tags=TAGS)
def attendance_today(company_id):
    """Today: me, and the people below me (the owner sees everybody)."""
    return _days(today_in(get_company(g.company_id)))


@bp.put(f"{BASE}/attendance/<uuid:member_id>")
@auth_required()
@company_access(role="staff")
@spec.validate(
    json=DayIn,
    resp=Response(HTTP_200=DaysOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut, HTTP_422=ErrorOut),
    tags=TAGS,
)
def set_attendance(company_id, member_id):
    """Set a day: the person for themselves, or the owner or somebody above for them."""
    body: DayIn = request.context.json
    day = body.day or today_in(get_company(g.company_id))
    attendance.set_day(g.company_id, member_id, day, body.kind, body.note, user_id=current_user.id)
    return _days(day)
