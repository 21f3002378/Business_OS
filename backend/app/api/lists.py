"""Lists the owner asked for and approved: read them, fill them in, ask for another one."""

import uuid
from typing import Any

from flask import Blueprint, g, request
from flask_security import auth_required, current_user
from pydantic import BaseModel, ConfigDict, Field
from spectree import Response

from app.api.schemas import ErrorOut
from app.api.spec import spec
from app.core.errors import AppError, PostMissingError
from app.core.history import Actor, audit
from app.core.scope import company_access
from app.core.transaction import transaction
from app.services.company import posts
from app.services.records import list_check, lists
from app.services.work import tasks
from app.workforce.tool_maker import DESIGN_LIST

bp = Blueprint("lists", __name__)
TAGS = ["Lists"]
BASE = "/companies/<uuid:company_id>/lists"
POST = "tool_maker"


class FieldOut(BaseModel):
    key: str
    label: str
    kind: str
    options: list[str] = []


class ListOut(BaseModel):
    id: uuid.UUID
    name: str
    purpose: str
    title_field: str
    may_change: bool


class ListsOut(BaseModel):
    lists: list[ListOut]


class RowOut(BaseModel):
    id: uuid.UUID
    data: dict[str, Any]


class OneListOut(ListOut):
    fields: list[FieldOut]
    rows: list[RowOut]


class RowIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    data: dict[str, Any]


class RowIdOut(BaseModel):
    id: uuid.UUID


class AskIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    words: str = Field(min_length=3, max_length=1000)
    list_id: uuid.UUID | None = None


class AskOut(BaseModel):
    task_id: uuid.UUID


class ReminderOut(BaseModel):
    list_id: uuid.UUID
    list: str
    row_id: uuid.UUID
    what: str
    label: str
    day: str


class RemindersOut(BaseModel):
    reminders: list[ReminderOut]


class DoneOut(BaseModel):
    ok: bool = True


def _viewer() -> lists.Viewer:
    return lists.Viewer(g.company_id, current_user.id, owner=g.company_role == "owner")


def _actor() -> Actor:
    return Actor.for_user(current_user)


def _head(found, viewer: lists.Viewer) -> dict[str, Any]:
    return {
        "id": found.id,
        "name": found.name,
        "purpose": found.definition.get("purpose", ""),
        "title_field": found.definition["title_field"],
        "may_change": viewer.may_change(found),
    }


@bp.get(BASE)
@auth_required()
@company_access(role="staff")
@spec.validate(resp=Response(HTTP_200=ListsOut, HTTP_404=ErrorOut), tags=TAGS)
def index(company_id):
    """The lists this login may read."""
    viewer = _viewer()
    found = lists.all_lists(g.company_id, viewer)
    return ListsOut(lists=[ListOut(**_head(each, viewer)) for each in found])


@bp.get(f"{BASE}/reminders")
@auth_required()
@company_access(role="staff")
@spec.validate(resp=Response(HTTP_200=RemindersOut, HTTP_404=ErrorOut), tags=TAGS)
def reminders(company_id):
    """Lines of lists whose date has come near."""
    return RemindersOut(reminders=lists.due(g.company_id, _viewer()))


@bp.post(f"{BASE}/ask")
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=AskIn,
    resp=Response(
        HTTP_201=AskOut,
        HTTP_403=ErrorOut,
        HTTP_404=ErrorOut,
        HTTP_409=ErrorOut,
        HTTP_422=ErrorOut,
    ),
    tags=TAGS,
)
def ask(company_id):
    """Ask the Tool maker for a new list, or for a change of one. It comes back as a request."""
    body: AskIn = request.context.json
    if list_check.is_secret(body.words):
        # Before any task or model call. The words are not kept: they may hold a real number
        with transaction():
            audit(g.company_id, "list.refused", actor=_actor(), target_type="list")
        raise AppError(list_check.SECRET_REFUSAL, code="secret_refused", status=422)
    member = posts.holder_of(g.company_id, POST)
    if member is None or member.kind != "ai":
        raise PostMissingError(
            "Nobody makes lists yet: there is no Tool maker. Add one under Control, Team.",
            fields=[{"field": POST, "message": "Tool maker"}],
        )
    given: dict[str, Any] = {"words": body.words}
    if body.list_id:
        lists.get_list(g.company_id, body.list_id, _viewer())
        given["list_id"] = str(body.list_id)
    task, _ = tasks.create_task(
        g.company_id,
        type=DESIGN_LIST,
        title="Change a list" if body.list_id else "A new list",
        member=member,
        actor=_actor(),
        input=given,
    )
    return AskOut(task_id=task.id), 201


@bp.get(f"{BASE}/<uuid:list_id>")
@auth_required()
@company_access(role="staff")
@spec.validate(resp=Response(HTTP_200=OneListOut, HTTP_404=ErrorOut), tags=TAGS)
def show(company_id, list_id):
    """One list with its fields and lines."""
    viewer = _viewer()
    found = lists.get_list(g.company_id, list_id, viewer)
    return OneListOut(
        **_head(found, viewer),
        fields=[FieldOut(**field) for field in lists.fields_for(found, viewer)],
        rows=[RowOut(**row) for row in lists.rows_of(found, viewer)],
    )


@bp.post(f"{BASE}/<uuid:list_id>/archive")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=DoneOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut), tags=TAGS)
def archive(company_id, list_id):
    """Put a list away. Its lines are kept."""
    lists.archive_list(g.company_id, list_id, actor=_actor())
    return DoneOut()


@bp.post(f"{BASE}/<uuid:list_id>/rows")
@auth_required()
@company_access(role="staff")
@spec.validate(
    json=RowIn,
    resp=Response(HTTP_201=RowIdOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut, HTTP_422=ErrorOut),
    tags=TAGS,
)
def add_row(company_id, list_id):
    """Add a line to a list."""
    row_id = lists.save_row(
        g.company_id, list_id, request.context.json.data, _viewer(), actor=_actor()
    )
    return RowIdOut(id=row_id), 201


@bp.patch(f"{BASE}/<uuid:list_id>/rows/<uuid:row_id>")
@auth_required()
@company_access(role="staff")
@spec.validate(
    json=RowIn,
    resp=Response(HTTP_200=RowIdOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut, HTTP_422=ErrorOut),
    tags=TAGS,
)
def change_row(company_id, list_id, row_id):
    """Change the named fields of a line."""
    lists.save_row(
        g.company_id, list_id, request.context.json.data, _viewer(), actor=_actor(), row_id=row_id
    )
    return RowIdOut(id=row_id)


@bp.post(f"{BASE}/<uuid:list_id>/rows/<uuid:row_id>/archive")
@auth_required()
@company_access(role="staff")
@spec.validate(resp=Response(HTTP_200=DoneOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut), tags=TAGS)
def archive_row(company_id, list_id, row_id):
    """Put a line away."""
    lists.archive_row(g.company_id, list_id, row_id, _viewer(), actor=_actor())
    return DoneOut()
