"""Asking Vikram, the Researcher, which teams a business like this needs (S45-08).

For the owner only: a staff login gets the same answer as for a company it does not belong to.
"""

from __future__ import annotations

import uuid

from flask import Blueprint, g, request
from flask_security import auth_required, current_user
from pydantic import BaseModel, ConfigDict, Field
from spectree import Response

from app.api.schemas import ErrorOut
from app.api.spec import spec
from app.core.history import Actor
from app.core.scope import company_access
from app.services.company import research

bp = Blueprint("research", __name__)
TAGS = ["Research"]
BASE = "/companies/<uuid:company_id>/research"
_ERRORS = {"HTTP_403": ErrorOut, "HTTP_404": ErrorOut, "HTTP_409": ErrorOut, "HTTP_422": ErrorOut}


class AskIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=2000)


class AskOut(BaseModel):
    task_id: uuid.UUID


class TeamOut(BaseModel):
    key: str
    title: str


class AnswerOut(BaseModel):
    state: str = Field(description="working, answered, not_known or needs_help")
    lines: list[str]
    teams: list[TeamOut] = Field(description="The catalog teams the answer names")
    reason: str | None


@bp.post(f"{BASE}/ask")
@auth_required()
@company_access(role="owner")
@spec.validate(json=AskIn, resp=Response(HTTP_201=AskOut, **_ERRORS), tags=TAGS)
def ask_vikram(company_id):
    """Ask Vikram which teams a business like this needs. The answer comes in a minute."""
    body: AskIn = request.context.json
    task_id = research.ask(
        g.company_id,
        body.question,
        actor=Actor.for_user(current_user),
        user_id=current_user.id,
    )
    return AskOut(task_id=task_id), 201


@bp.get(f"{BASE}/answers/by-task/<uuid:task_id>")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=AnswerOut, **_ERRORS), tags=TAGS)
def answer_of_task(company_id, task_id):
    """Vikram's answer to one question, or that he is still at it."""
    return AnswerOut.model_validate(research.answer_of(g.company_id, task_id))
