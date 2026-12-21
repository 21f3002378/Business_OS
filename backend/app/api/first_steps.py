"""The first steps of a new company, and adding a contact by hand (sprint 12). Owner only."""

import uuid
from typing import Literal

from flask import Blueprint, g, request
from flask_security import auth_required, current_user
from pydantic import BaseModel, ConfigDict, Field
from spectree import Response

from app.api.schemas import ErrorOut
from app.api.spec import spec
from app.core.history import Actor
from app.core.scope import company_access
from app.services.company import first_steps
from app.services.records.contacts import create_contact

bp = Blueprint("first_steps", __name__)
TAGS = ["First steps"]
BASE = "/companies/<uuid:company_id>"


class StepOut(BaseModel):
    key: str
    title: str
    help: str
    page: str
    done: bool


class FirstStepsOut(BaseModel):
    active: bool = Field(description="False for a company that has no list, or hid it")
    stage: str | None = Field(description="start, runs, or null before the first answer")
    stages: dict[str, str]
    steps: list[StepOut]
    next: StepOut | None
    needs: str
    stops: str
    started: bool


class StageIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stage: Literal["start", "runs"]


class SayIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    needs: str | None = Field(default=None, max_length=1000)
    stops: str | None = Field(default=None, max_length=1000)


class ContactIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    kind: Literal["customer", "supplier"]
    name: str = Field(min_length=1, max_length=120)
    phone: str | None = Field(default=None, max_length=40)


class ContactMadeOut(BaseModel):
    id: uuid.UUID


def _out(found: first_steps.FirstSteps) -> FirstStepsOut:
    def one(step):
        return None if step is None else StepOut(**step.__dict__)

    return FirstStepsOut(
        active=found.active,
        stage=found.stage,
        stages=found.stages,
        steps=[one(step) for step in found.steps],
        next=one(found.next),
        needs=found.needs,
        stops=found.stops,
        started=found.started,
    )


def _actor() -> Actor:
    return Actor.for_user(current_user)


@bp.get(f"{BASE}/first-steps")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=FirstStepsOut, HTTP_404=ErrorOut), tags=TAGS)
def get_steps(company_id):
    """The list, with what is done already."""
    return _out(first_steps.look(g.company_id))


@bp.put(f"{BASE}/first-steps/stage")
@auth_required()
@company_access(role="owner")
@spec.validate(json=StageIn, resp=Response(HTTP_200=FirstStepsOut, HTTP_409=ErrorOut), tags=TAGS)
def put_stage(company_id):
    """Do you sell already? Chooses the list. Until you start, only the morning brief runs."""
    first_steps.choose_stage(g.company_id, request.context.json.stage, actor=_actor())
    return _out(first_steps.look(g.company_id))


@bp.put(f"{BASE}/first-steps/answers")
@auth_required()
@company_access(role="owner")
@spec.validate(json=SayIn, resp=Response(HTTP_200=FirstStepsOut, HTTP_409=ErrorOut), tags=TAGS)
def put_answers(company_id):
    """What you need to begin, and what stops you, in your own words."""
    body: SayIn = request.context.json
    first_steps.say(g.company_id, needs=body.needs, stops=body.stops, actor=_actor())
    return _out(first_steps.look(g.company_id))


@bp.post(f"{BASE}/first-steps/started")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=FirstStepsOut, HTTP_409=ErrorOut), tags=TAGS)
def post_started(company_id):
    """I have started: the employees' schedules switch on."""
    first_steps.started(g.company_id, actor=_actor())
    return _out(first_steps.look(g.company_id))


@bp.post(f"{BASE}/first-steps/hide")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=FirstStepsOut, HTTP_409=ErrorOut), tags=TAGS)
def post_hide(company_id):
    first_steps.hide(g.company_id, actor=_actor())
    return _out(first_steps.look(g.company_id))


@bp.post(f"{BASE}/contacts")
@auth_required()
@company_access(role="owner")
@spec.validate(json=ContactIn, resp=Response(HTTP_200=ContactMadeOut, HTTP_422=ErrorOut), tags=TAGS)
def add_contact(company_id):
    """A customer or a seller, by hand."""
    body: ContactIn = request.context.json
    contact = create_contact(
        g.company_id, kind=body.kind, name=body.name, phone=body.phone or None, actor=_actor()
    )
    return ContactMadeOut(id=contact.id)
