"""Write down what happened, see it again, take it back (sprint 11). For the owner only (D29)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from flask import Blueprint, g, request
from flask_security import auth_required, current_user
from pydantic import BaseModel, ConfigDict, Field
from spectree import Response

from app.api.schemas import ErrorOut, PageIn
from app.api.spec import spec
from app.core.history import Actor
from app.core.scope import company_access
from app.core.writing_local import changes_for, words_for
from app.models.written import WrittenDown
from app.services.company.companies import get_company
from app.services.talk import writing

bp = Blueprint("writing", __name__)
BASE = "/companies/<uuid:company_id>/written-down"
TAGS = ["Written down"]


class ThingIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: str = Field(max_length=32)
    data: dict[str, Any] = Field(default_factory=dict)
    answers: dict[str, str] = Field(default_factory=dict, description="Question key -> answer")
    seen: str = Field(default="", max_length=1000, description="The words of the card seen")


class LookIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    things: list[ThingIn] = Field(min_length=1, max_length=writing.MAX_PER_TAP)


class QuestionOut(BaseModel):
    key: str
    text: str
    options: list[dict[str, str]]


class ChangeOut(BaseModel):
    what: str = Field(description="cash or stock")
    name: str
    before: str
    after: str


class CardOut(BaseModel):
    kind: str
    label: str
    sentence: str
    words: str | None = Field(
        default=None, description="The same sentence in the language of the login, if not English"
    )
    changes: list[ChangeOut] = Field(default_factory=list, description="Before and after")
    notes: list[str]
    questions: list[QuestionOut]
    problems: list[str]
    ready: bool
    data: dict[str, Any]


class LookOut(BaseModel):
    cards: list[CardOut]
    ready: bool


class SaveIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    group_id: uuid.UUID = Field(description="Made by the page; a second press sends the same")
    sentence: str | None = Field(default=None, max_length=2000)
    things: list[ThingIn] = Field(min_length=1, max_length=writing.MAX_PER_TAP)


class WrittenOut(BaseModel):
    id: uuid.UUID
    group_id: uuid.UUID
    kind: str
    happened_on: date
    sentence: str | None
    card: str
    notes: list[str]
    undone: bool
    undone_because: str | None
    created_at: datetime


class SavedOut(BaseModel):
    items: list[WrittenOut]
    new: bool


class WrittenListOut(BaseModel):
    items: list[WrittenOut]
    next_cursor: str | None


class UndoIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    because: str = Field(min_length=1, max_length=writing.BECAUSE_LIMIT)


class KindOut(BaseModel):
    key: str
    label: str
    fields: list[dict[str, Any]]


class KindsOut(BaseModel):
    kinds: list[KindOut]


def card_of(kind, found) -> CardOut:
    return CardOut(
        kind=found.kind,
        label=kind.label,
        sentence=found.sentence,
        notes=found.notes,
        questions=[
            QuestionOut(
                key=q.key, text=q.text, options=[{"value": v, "label": t} for v, t in q.options]
            )
            for q in found.questions
        ],
        problems=found.problems,
        ready=found.ready,
        data=found.data,
    )


def _out(row: WrittenDown) -> WrittenOut:
    return WrittenOut(
        id=row.id,
        group_id=row.group_id,
        kind=row.kind,
        happened_on=row.happened_on,
        sentence=row.sentence,
        card=row.data.get("card", ""),
        notes=row.data.get("notes", []),
        undone=row.undone_at is not None,
        undone_because=row.undone_because,
        created_at=row.created_at,
    )


def _things(items: list[ThingIn]) -> list[writing.Thing]:
    return [writing.Thing(i.kind, i.data, i.answers, i.seen) for i in items]


@bp.get(f"{BASE}/kinds")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=KindsOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut), tags=TAGS)
def kinds(company_id):
    """What can be written down in this company, and the blanks of each (for the forms)."""
    return KindsOut(
        kinds=[
            KindOut(
                key=kind.key,
                label=kind.label,
                fields=[
                    {
                        "name": f.name,
                        "label": f.label,
                        "kind": f.kind,
                        "required": f.required,
                        "choices": list(f.choices),
                    }
                    for f in kind.fields
                ],
            )
            for kind in writing.kinds_for(g.company_id)
        ]
    )


@bp.post(f"{BASE}/look")
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=LookIn,
    resp=Response(HTTP_200=LookOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut, HTTP_422=ErrorOut),
    tags=TAGS,
)
def look(company_id):
    """Say back what was understood. Nothing is saved."""
    body: LookIn = request.context.json
    company = get_company(g.company_id)
    cards = []
    for thing in _things(body.things):
        kind, found = writing.look(g.company_id, thing)
        card = card_of(kind, found)
        card.words = words_for(company, found, current_user.language)
        card.changes = [ChangeOut(**each) for each in changes_for(company, found)]
        cards.append(card)
    return LookOut(cards=cards, ready=all(card.ready for card in cards))


@bp.post(BASE)
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=SaveIn,
    resp=Response(
        HTTP_201=SavedOut,
        HTTP_200=SavedOut,
        HTTP_403=ErrorOut,
        HTTP_404=ErrorOut,
        HTTP_409=ErrorOut,
        HTTP_422=ErrorOut,
    ),
    tags=TAGS,
)
def save(company_id):
    """Save what the owner saw. The same ``group_id`` counts once (200 the second time)."""
    body: SaveIn = request.context.json
    rows, made = writing.save(
        g.company_id,
        body.group_id,
        _things(body.things),
        sentence=body.sentence,
        user_id=current_user.id,
        actor=Actor.for_user(current_user),
    )
    return SavedOut(items=[_out(row) for row in rows], new=made), (201 if made else 200)


@bp.get(BASE)
@auth_required()
@company_access(role="owner")
@spec.validate(
    query=PageIn,
    resp=Response(HTTP_200=WrittenListOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut),
    tags=TAGS,
)
def list_written(company_id):
    """What was written down, newest first."""
    query: PageIn = request.context.query
    page = writing.list_written(g.company_id, cursor=query.cursor, limit=query.limit)
    return WrittenListOut(items=[_out(row) for row in page.items], next_cursor=page.next_cursor)


@bp.post(f"{BASE}/<uuid:written_id>/undo")
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=UndoIn,
    resp=Response(
        HTTP_200=WrittenOut,
        HTTP_403=ErrorOut,
        HTTP_404=ErrorOut,
        HTTP_409=ErrorOut,
        HTTP_422=ErrorOut,
    ),
    tags=TAGS,
)
def undo(company_id, written_id):
    """Take it back, with a reason. Nothing is deleted."""
    body: UndoIn = request.context.json
    row = writing.undo(
        g.company_id,
        written_id,
        body.because,
        user_id=current_user.id,
        actor=Actor.for_user(current_user),
    )
    return _out(row)
