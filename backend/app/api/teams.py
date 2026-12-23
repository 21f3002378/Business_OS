"""The teams of the catalog and where each one stands in this company (S45-01); HR's team card,
the setup and the first-week list (S45-07). Owner only."""

from __future__ import annotations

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
from app.services.company import team_plan, team_setup, teams

bp = Blueprint("teams", __name__)
TAGS = ["Team"]
PATH = "/companies/<uuid:company_id>/teams"


class TeamPostOut(BaseModel):
    key: str
    title: str
    required: bool
    offered: bool = Field(description="False: this business cannot have the post")
    held: bool
    holder: str | None = Field(description="ai or person; none: nobody")
    holder_name: str | None
    person_only: bool
    offered_as_ai: bool
    tested: list[str]
    credits_a_month: int


class TeamWorkflowOut(BaseModel):
    key: str
    title: str
    installed: bool
    enabled: bool
    missing_for: list[str] = Field(description="The posts it waits for")
    comes_from: list[dict[str, str | None]] = Field(
        description="Posts of another team or the CEO: {post, team}; team none: the CEO"
    )


class TeamRuleOut(BaseModel):
    key: str
    present: bool
    enabled: bool
    off_by_owner: bool
    label: str | None


class TeamNeedOut(BaseModel):
    kind: str
    key: str
    met: bool
    reason: str | None


class TeamOut(BaseModel):
    key: str
    version: int
    title: str
    about: str
    department: str
    department_there: bool
    set_up: bool = Field(description="Every required post is held")
    needs_met: bool
    missing_need: str | None = Field(description="The first reason it cannot be set up")
    credits_a_month: int = Field(description="About, worked out by code")
    posts: list[TeamPostOut]
    workflows: list[TeamWorkflowOut]
    rules: list[TeamRuleOut]
    needs: list[TeamNeedOut]


class TeamsOut(BaseModel):
    teams: list[TeamOut]


@bp.get(PATH)
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=TeamsOut, HTTP_404=ErrorOut), tags=TAGS)
def list_teams(company_id):
    """Every team of the catalog: its posts, workflows, rules, needs and credits a month."""
    return TeamsOut(
        teams=[
            TeamOut(**teams.as_dict(teams.team_state(g.company_id, key)))
            for key in teams.all_teams()
        ]
    )


# --- HR's team card and the setup (S45-07) ----------------------------------------------------


class CardRowOut(BaseModel):
    key: str
    title: str
    name: str
    kind: str = Field(description="ai or person, as it would be added")
    person_only: bool
    offered_as_ai: bool
    tested: list[str]
    credits_a_month: int
    does: str
    required: bool
    ticked: bool = Field(description="Ticked at first: the required posts")


class HeldOut(BaseModel):
    key: str
    title: str
    holder: str | None
    holder_name: str | None


class CardWorkflowOut(BaseModel):
    key: str
    title: str
    installed: bool
    enabled: bool
    says: str = Field(description="On already, on when added, or what it waits for")


class CardRuleOut(BaseModel):
    key: str
    label: str | None
    present: bool
    enabled: bool
    off_by_owner: bool
    says: str


class CardTeamOut(BaseModel):
    key: str
    version: int
    title: str
    about: str
    department: str
    department_there: bool


class TeamCardOut(BaseModel):
    group_id: uuid.UUID
    team: CardTeamOut
    set_up: bool
    rows: list[CardRowOut]
    held: list[HeldOut]
    workflows: list[CardWorkflowOut]
    rules: list[CardRuleOut]
    needs: list[TeamNeedOut]
    needs_met: bool = Field(description="False: no Add; missing_need says why")
    missing_need: str | None
    credits_a_month: int
    by: str | None = Field(description="Pooja's name when an AI employee holds HR")


class SetUpRowIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str = Field(max_length=80)
    kind: Literal["ai", "person"]
    name: str = Field(default="", max_length=120)


class SetUpIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    group_id: uuid.UUID
    rows: list[SetUpRowIn] = Field(default=[], max_length=team_plan.MOST)
    proposal_id: uuid.UUID | None = None


class SetUpOut(BaseModel):
    team: str
    group_id: uuid.UUID
    member_ids: list[uuid.UUID]
    posts: list[str]
    workflows: list[str] = Field(description="Installed now")
    rules: list[str] = Field(description="Switched on again")
    again: bool = Field(description="The same press as before: nothing new was done")
    first_week_by: str | None = Field(default=None, description="Pooja's name, or none: code's")


class FirstWeekOut(BaseModel):
    team: str
    state: Literal["none", "writing", "written"]
    text: str | None
    plain: bool | None = Field(description="True: code's plain list")
    says: str | None


_ERRORS = {"HTTP_404": ErrorOut, "HTTP_409": ErrorOut, "HTTP_422": ErrorOut}


@bp.get(f"{PATH}/<string:key>/card")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=TeamCardOut, **_ERRORS), tags=TAGS)
def team_card(company_id, key):
    """The team card, made by code: the posts to tick, what will run, the needs, the credits."""
    return TeamCardOut(**team_setup.card_of(g.company_id, key))


@bp.post(f"{PATH}/<string:key>/set-up")
@auth_required()
@company_access(role="owner")
@spec.validate(json=SetUpIn, resp=Response(HTTP_200=SetUpOut, **_ERRORS), tags=TAGS)
def set_up_team(company_id, key):
    """Add these: the ticked posts, the team's workflows and rules, all or nothing, once."""
    body: SetUpIn = request.context.json
    done = team_setup.apply(
        g.company_id,
        key,
        body.group_id,
        [row.model_dump() for row in body.rows],
        actor=Actor.for_user(current_user),
        proposal_id=body.proposal_id,
    )
    return SetUpOut(**{name: done.get(name) for name in SetUpOut.model_fields if name in done})


@bp.get(f"{PATH}/<string:key>/first-week")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=FirstWeekOut, **_ERRORS), tags=TAGS)
def first_week(company_id, key):
    """The newest first-week list of the team, or that Pooja is still writing it."""
    return FirstWeekOut(**team_setup.first_week_of(g.company_id, key))
