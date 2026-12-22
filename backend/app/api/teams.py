"""The teams of the catalog and where each one stands in this company (S45-01). Owner only."""

from __future__ import annotations

from flask import Blueprint, g
from flask_security import auth_required
from pydantic import BaseModel, Field
from spectree import Response

from app.api.schemas import ErrorOut
from app.api.spec import spec
from app.core.scope import company_access
from app.services.company import teams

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
