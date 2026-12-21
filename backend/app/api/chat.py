"""The company chat: rooms, messages, giving work in a room (sprint 19)."""

import uuid
from datetime import datetime

from flask import Blueprint, g, request
from flask_security import auth_required, current_user
from pydantic import BaseModel, ConfigDict, Field
from spectree import Response

from app.api.schemas import ErrorOut
from app.api.spec import spec
from app.core.history import Actor
from app.core.scope import company_access
from app.services.talk import chat

bp = Blueprint("chat", __name__)
TAGS = ["Chat"]
BASE = "/companies/<uuid:company_id>/chat"


class RoomOut(BaseModel):
    id: uuid.UUID
    kind: str
    title: str
    unread: int
    # Everyone who opens a room is told that the owner can read it
    owner_reads: bool = True


class RoomsOut(BaseModel):
    rooms: list[RoomOut]


class MessageOut(BaseModel):
    id: uuid.UUID
    seq: int
    kind: str
    text: str
    by_name: str | None
    by_ai: bool
    mine: bool
    thread_id: uuid.UUID | None
    task_id: uuid.UUID | None
    approval_id: uuid.UUID | None
    # Where the work of a thread stands: given, running, done, ...
    status: str | None
    at: datetime


class MessagesIn(BaseModel):
    after: int = Field(default=0, ge=0)


class AnsweringOut(BaseModel):
    name: str
    title: str


class MessagesOut(BaseModel):
    room: RoomOut
    messages: list[MessageOut]
    # Who can be given work here, and how
    people: list["PersonOut"]
    # Who answers a question written in a room
    answering: list[AnsweringOut]


class RequestOut(BaseModel):
    type: str
    title: str


class PersonOut(BaseModel):
    id: uuid.UUID
    name: str
    title: str
    ai: bool
    requests: list[RequestOut]
    may_give: bool


MessagesOut.model_rebuild()


class WriteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=chat.LONGEST_MESSAGE + 1000)


class ReadIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    seq: int = Field(ge=0)


class GiveIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    member_id: uuid.UUID
    type: str | None = Field(default=None, max_length=64)
    title: str | None = Field(default=None, max_length=200)
    note: str | None = Field(default=None, max_length=1000)


def _actor() -> Actor:
    return Actor(kind="user", id=str(current_user.id))


def _room_out(room) -> RoomOut:
    return RoomOut(
        id=room.id,
        kind=room.kind,
        title=room.title,
        unread=chat.unread_of(g.company_id, current_user.id, room),
    )


def _message_out(found, names) -> MessageOut:
    member = names.get(found.by_member_id)
    return MessageOut(
        id=found.id,
        seq=found.seq,
        kind=found.kind,
        text=found.text,
        by_name=member.display_name if member else None,
        by_ai=bool(member and member.kind == "ai"),
        mine=found.by_user_id == current_user.id,
        thread_id=found.thread_id,
        task_id=found.task_id,
        approval_id=found.approval_id,
        status=chat.task_status_of(g.company_id, found.task_id) if found.kind == "work" else None,
        at=found.created_at,
    )


def _names(rows) -> dict:
    from app.extensions import db
    from app.models.org import Member

    ids = {row.by_member_id for row in rows if row.by_member_id}
    return (
        {
            each.id: each
            for each in db.session.scalars(
                db.select(Member).where(Member.company_id == g.company_id, Member.id.in_(ids))
            )
        }
        if ids
        else {}
    )


def _person_out(who) -> PersonOut:
    member = who.member
    return PersonOut(
        id=member.id,
        name=member.display_name,
        title=member.title,
        ai=member.kind == "ai",
        requests=[RequestOut(type=each.work.key, title=each.work.title) for each in who.requests],
        may_give=who.may_give,
    )


def _page(room_id, after: int) -> MessagesOut:
    room, rows = chat.messages(g.company_id, current_user.id, room_id, after_seq=after)
    names = _names(rows)
    return MessagesOut(
        room=_room_out(room),
        messages=[_message_out(each, names) for each in rows],
        people=[_person_out(each) for each in chat.people_in(g.company_id, current_user.id, room)],
        answering=[
            AnsweringOut(name=each.display_name, title=each.title)
            for each in chat.answering(g.company_id)
        ],
    )


@bp.get(f"{BASE}/rooms")
@auth_required()
@company_access(role="staff")
@spec.validate(resp=Response(HTTP_200=RoomsOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut), tags=TAGS)
def rooms(company_id):
    """The rooms this login may read: the owner reads all."""
    from app.extensions import db

    found = chat.rooms_of(g.company_id, current_user.id)
    out = RoomsOut(rooms=[_room_out(each) for each in found])
    db.session.commit()
    return out


@bp.get(f"{BASE}/rooms/<uuid:room_id>/messages")
@auth_required()
@company_access(role="staff")
@spec.validate(
    query=MessagesIn,
    resp=Response(HTTP_200=MessagesOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut),
    tags=TAGS,
)
def room_messages(company_id, room_id):
    query: MessagesIn = request.context.query
    return _page(room_id, query.after)


@bp.post(f"{BASE}/rooms/<uuid:room_id>/messages")
@auth_required()
@company_access(role="staff")
@spec.validate(
    json=WriteIn,
    resp=Response(HTTP_200=MessageOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut, HTTP_422=ErrorOut),
    tags=TAGS,
)
def write_message(company_id, room_id):
    """Words, kept as they are. They approve nothing and start nothing by themselves."""
    body: WriteIn = request.context.json
    found = chat.write(g.company_id, current_user.id, room_id, body.text, actor=_actor())
    return _message_out(found, {})


@bp.post(f"{BASE}/rooms/<uuid:room_id>/read")
@auth_required()
@company_access(role="staff")
@spec.validate(json=ReadIn, resp=Response(HTTP_204=None, HTTP_404=ErrorOut), tags=TAGS)
def read_room(company_id, room_id):
    body: ReadIn = request.context.json
    chat.read_up_to(g.company_id, current_user.id, room_id, body.seq)
    return "", 204


@bp.post(f"{BASE}/rooms/<uuid:room_id>/work")
@auth_required()
@company_access(role="staff")
@spec.validate(
    json=GiveIn,
    resp=Response(
        HTTP_200=MessageOut,
        HTTP_403=ErrorOut,
        HTTP_404=ErrorOut,
        HTTP_409=ErrorOut,
        HTTP_422=ErrorOut,
    ),
    tags=TAGS,
)
def give_work(company_id, room_id):
    """Give work in a room: an AI employee gets one of its kinds of work (owner only), a
    person gets a title (from somebody above them). The line opens a thread."""
    body: GiveIn = request.context.json
    found = chat.give_work(
        g.company_id,
        current_user.id,
        room_id,
        body.member_id,
        type=body.type,
        title=body.title,
        note=body.note,
        actor=_actor(),
    )
    return _message_out(found, {})
