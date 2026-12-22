"""API of the doubts of a video order (S38-07). Owner only: the owner sends and decides (D103)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from flask import Blueprint, g, request
from flask_security import auth_required, current_user
from pydantic import BaseModel, ConfigDict, Field
from spectree import Response

from app.api.schemas import ErrorOut
from app.api.spec import spec
from app.core.history import Actor
from app.core.scope import company_access
from app.engine.packs import pack_required
from app.packs.video import doubting
from app.packs.video.doubts import answer_within_hours

bp = Blueprint("video", __name__)
BASE = "/companies/<uuid:company_id>/video/orders/<uuid:enquiry_id>/doubts"
TAGS = ["Video"]
KEY = "video"
_ERRORS = {"HTTP_403": ErrorOut, "HTTP_404": ErrorOut, "HTTP_409": ErrorOut, "HTTP_422": ErrorOut}


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ChoiceOut(BaseModel):
    key: str
    label: str


class DoubtOut(BaseModel):
    id: uuid.UUID
    key: str
    source: str
    about: list[str]
    question: str
    choices: list[ChoiceOut]
    default: str
    state: str
    answer: str | None
    # What the Support agent found in the client's answer, to be checked by the owner
    proposed: str | None
    defaulted: bool
    words: str


class MessageOut(BaseModel):
    id: uuid.UUID
    text: str
    sent_on: datetime | None
    answer_text: str | None


class DoubtsOut(BaseModel):
    doubts: list[DoubtOut]
    ask: MessageOut | None
    note: MessageOut | None
    answer_within_hours: int


class AnswerIn(_In):
    text: str = Field(min_length=1, max_length=12000)


class UseIn(_In):
    # The owner may change one answer by hand: {doubt id: key of the choice}
    chosen: dict[uuid.UUID, str] = Field(default_factory=dict)


def _actor() -> Actor:
    return Actor.for_user(current_user)


def _message(rows: list[Any], kind: str) -> MessageOut | None:
    mine = [each for each in rows if each.kind == kind]
    return MessageOut.model_validate(mine[-1], from_attributes=True) if mine else None


def _panel(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> DoubtsOut:
    rows = doubting.messages_of(company_id, enquiry_id)
    return DoubtsOut(
        doubts=[
            DoubtOut(
                id=each.id,
                key=each.key,
                source=each.source,
                about=list(each.about),
                question=each.question,
                choices=[ChoiceOut(**choice) for choice in each.choices],
                default=each.default,
                state=each.state,
                answer=each.answer,
                proposed=each.proposed,
                defaulted=each.defaulted,
                words=str((each.detail or {}).get("words", "")),
            )
            for each in doubting.doubts_of(company_id, enquiry_id)
        ],
        ask=_message(rows, "ask"),
        note=_message(rows, "note"),
        answer_within_hours=answer_within_hours(),
    )


@bp.get(BASE)
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(resp=Response(HTTP_200=DoubtsOut, **_ERRORS), tags=TAGS)
def get_doubts(company_id, enquiry_id):
    """The doubts of an order, the message to the client and what came back."""
    return _panel(g.company_id, enquiry_id)


@bp.post(f"{BASE}/sent")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(resp=Response(HTTP_200=DoubtsOut, **_ERRORS), tags=TAGS)
def doubts_sent(company_id, enquiry_id):
    """The owner says that the message was sent to the client. The app sends nothing."""
    doubting.mark_sent(g.company_id, enquiry_id, actor=_actor())
    return _panel(g.company_id, enquiry_id)


@bp.post(f"{BASE}/answer")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(json=AnswerIn, resp=Response(HTTP_200=DoubtsOut, **_ERRORS), tags=TAGS)
def doubts_answer(company_id, enquiry_id):
    """What the client wrote back, pasted by the owner. The Support agent reads it."""
    body: AnswerIn = request.context.json
    doubting.paste_answer(g.company_id, enquiry_id, body.text, actor=_actor())
    return _panel(g.company_id, enquiry_id)


@bp.post(f"{BASE}/use")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(json=UseIn, resp=Response(HTTP_200=DoubtsOut, **_ERRORS), tags=TAGS)
def doubts_use(company_id, enquiry_id):
    """Use the answers that were read, after the owner has looked at them."""
    body: UseIn = request.context.json
    doubting.use_answers(g.company_id, enquiry_id, chosen=body.chosen, actor=_actor())
    return _panel(g.company_id, enquiry_id)


@bp.post(f"{BASE}/note-sent")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(resp=Response(HTTP_200=DoubtsOut, **_ERRORS), tags=TAGS)
def doubts_note_sent(company_id, enquiry_id):
    """The owner says that the note about the used defaults was sent."""
    doubting.mark_note_sent(g.company_id, enquiry_id, actor=_actor())
    return _panel(g.company_id, enquiry_id)
