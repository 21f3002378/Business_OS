"""The weekly look: Aditi's cards, the owner's presses, "Look now" and "Start the weekly look"
(S45-06, D274, D281). Owner only: a staff login gets the same answer as for a company it does
not belong to. Nothing is approved by a sentence (D81): each press calls a service directly.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Literal

from flask import Blueprint, g, request
from flask_security import auth_required, current_user
from pydantic import BaseModel, ConfigDict, Field
from spectree import Response

from app.api.schemas import ErrorOut
from app.api.spec import spec
from app.core.history import Actor
from app.core.scope import company_access
from app.services.company import management as proposals
from app.workforce import management

bp = Blueprint("management", __name__)
TAGS = ["Management"]
BASE = "/companies/<uuid:company_id>/management"
_ERRORS = {"HTTP_404": ErrorOut, "HTTP_409": ErrorOut, "HTTP_422": ErrorOut}


class ProposalsIn(BaseModel):
    state: Literal["open", "done", "not_now", "outdated"] = "open"


class ProposalOut(BaseModel):
    id: uuid.UUID
    kind: str = Field(description="add_team, add_post, switch_on, switch_off or change_setting")
    target: str = Field(description="A team key, a post key, a rule key or workflow.setting")
    title: str = Field(description="Code's words")
    reasons: list[str] = Field(description="Code's fact sentences, each with its number")
    credits_a_month: int | None
    value: dict[str, Any] | None = Field(description="{before, after} for a setting")
    by_code: bool = Field(description="Code chose it: the model's answer stayed wrong")
    week_of: date
    state: str
    later: bool = Field(description="Put aside with Later; still open")
    button: str = Field(description="The words of the one main button")
    opens: str | None = Field(description="team or post: the press opens that card; else none")
    created_at: datetime


class ProposalsOut(BaseModel):
    proposals: list[ProposalOut]
    has_weekly_look: bool = Field(description="False: show Start the weekly look")


class EmptyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DoOut(BaseModel):
    proposal: ProposalOut
    done: bool = Field(description="True: the switch or the setting was changed")
    opens: str | None = Field(description="team or post: open that card with proposal_id")
    target: str


class StartOut(BaseModel):
    task_id: uuid.UUID
    started: bool = Field(description="False: today's look had started already")


class SetUpOut(BaseModel):
    work_added: bool
    installed: bool


def _actor() -> Actor:
    return Actor.for_user(current_user)


@bp.get(f"{BASE}/proposals")
@auth_required()
@company_access(role="owner")
@spec.validate(query=ProposalsIn, resp=Response(HTTP_200=ProposalsOut, **_ERRORS), tags=TAGS)
def list_proposals(company_id):
    """Aditi's cards in one state, the open ones by default; those put aside come last."""
    query: ProposalsIn = request.context.query
    return ProposalsOut(
        proposals=[ProposalOut(**card) for card in proposals.open_cards(g.company_id, query.state)],
        has_weekly_look=management.has_weekly_look(g.company_id),
    )


@bp.post(f"{BASE}/proposals/<uuid:proposal_id>/do")
@auth_required()
@company_access(role="owner")
@spec.validate(json=EmptyIn, resp=Response(HTTP_200=DoOut, **_ERRORS), tags=TAGS)
def do_proposal(company_id, proposal_id):
    """The card's main button: a switch or a setting is changed now; a team or a post opens
    its card, and the proposal is done when that card's Add succeeds."""
    found = proposals.do(g.company_id, proposal_id, actor=_actor())
    return DoOut(
        proposal=ProposalOut(**found["card"]),
        done=found["done"],
        opens=found["opens"],
        target=found["target"],
    )


@bp.post(f"{BASE}/proposals/<uuid:proposal_id>/not-now")
@auth_required()
@company_access(role="owner")
@spec.validate(json=EmptyIn, resp=Response(HTTP_200=ProposalOut, **_ERRORS), tags=TAGS)
def not_now(company_id, proposal_id):
    """Not now: the card is put away, and the same is not proposed for a few weeks."""
    return ProposalOut(**proposals.not_now(g.company_id, proposal_id, actor=_actor()))


@bp.post(f"{BASE}/proposals/<uuid:proposal_id>/later")
@auth_required()
@company_access(role="owner")
@spec.validate(json=EmptyIn, resp=Response(HTTP_200=ProposalOut, **_ERRORS), tags=TAGS)
def later(company_id, proposal_id):
    """Later: the card stays open, under the others."""
    return ProposalOut(**proposals.later(g.company_id, proposal_id, actor=_actor()))


@bp.post(f"{BASE}/start")
@auth_required()
@company_access(role="owner")
@spec.validate(json=EmptyIn, resp=Response(HTTP_200=StartOut, **_ERRORS), tags=TAGS)
def look_now(company_id):
    """Look now: the weekly look starts at once, at most once a day."""
    task, created = management.start_now(g.company_id, actor=_actor())
    return StartOut(task_id=task.id, started=created)


@bp.post(f"{BASE}/set-up")
@auth_required()
@company_access(role="owner")
@spec.validate(json=EmptyIn, resp=Response(HTTP_200=SetUpOut, **_ERRORS), tags=TAGS)
def start_weekly_look(company_id):
    """Start the weekly look, for a company made before it existed. A second press does nothing."""
    return SetUpOut(**management.start_for(g.company_id, actor=_actor()))
