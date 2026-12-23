"""The posts of a company: who holds each one, add, a person does it, take away (S16-08, D124)."""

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
from app.services.company import management, posts, team_plan
from app.services.talk import wishes

bp = Blueprint("posts", __name__)
TAGS = ["Team"]
PATH = "/companies/<uuid:company_id>/posts"


class PostOut(BaseModel):
    key: str
    title: str
    name: str = Field(description="The name an AI employee would get")
    department: str
    does: str
    stops_without: list[str] = Field(description="What waits while nobody holds this post")
    must: bool = Field(description="Only the CEO")
    holder: str | None = Field(description="ai or human; none: nobody")
    member_id: uuid.UUID | None
    holder_name: str | None
    person_only: bool = Field(default=False, description="Only a person can hold it")
    may_use: list[str] = Field(default=[], description="What it may use, in words")
    works: list[str] = Field(default=[], description="When it works, in words")
    credits_a_month: int = Field(default=0, description="For what runs by itself")
    tested: list[str] = Field(default=[], description="The exam of each work, in words")
    offered_as_ai: bool = Field(default=True, description="False until the exams are passed")
    own: bool = Field(default=False, description="The owner's own post (S47-08)")
    version: int | None = Field(default=None, description="Own posts: the version shown")


class PracticeOut(BaseModel):
    task_id: uuid.UUID


class WishOut(BaseModel):
    text: str
    on: str


class PostsOut(BaseModel):
    posts: list[PostOut]
    wishes: list[WishOut] = Field(default=[], description="What nobody could do yet, newest first")


class AiIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, max_length=120)
    # The weekly look's card this comes from: it is done with the same press (S45-06)
    proposal_id: uuid.UUID | None = None


class PersonIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    proposal_id: uuid.UUID | None = None


class EmptyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _out(post: posts.Post) -> PostOut:
    return PostOut(
        key=post.key,
        title=post.title,
        name=post.name,
        department=post.department,
        does=post.does,
        stops_without=post.stops_without,
        must=post.must,
        holder=post.holder,
        member_id=post.member_id,
        holder_name=post.holder_name,
        person_only=post.person_only,
        may_use=list(post.may_use),
        works=list(post.works),
        credits_a_month=post.credits_a_month,
        tested=list(post.tested),
        offered_as_ai=post.offered_as_ai,
        own=post.own,
        version=post.version,
    )


def _actor() -> Actor:
    return Actor.for_user(current_user)


@bp.get(PATH)
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=PostsOut, HTTP_404=ErrorOut), tags=TAGS)
def list_posts(company_id):
    """Every post this business can have, and who holds it."""
    return PostsOut(
        posts=[_out(post) for post in posts.catalogue(g.company_id)],
        wishes=[WishOut(**each) for each in wishes.recent(g.company_id)],
    )


@bp.post(f"{PATH}/<string:key>/ai")
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=AiIn,
    resp=Response(HTTP_200=PostOut, HTTP_404=ErrorOut, HTTP_409=ErrorOut, HTTP_422=ErrorOut),
    tags=TAGS,
)
def add_ai(company_id, key):
    """An AI employee takes this post, at work at once."""
    body: AiIn = request.context.json
    if body.proposal_id:
        management.add_post(
            g.company_id,
            key,
            kind="ai",
            name=body.name,
            proposal_id=body.proposal_id,
            actor=_actor(),
        )
    else:
        posts.add_ai_post(g.company_id, key, name=body.name, actor=_actor())
    return _out(posts.get_post(g.company_id, key))


@bp.post(f"{PATH}/<string:key>/practice")
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=EmptyIn,
    resp=Response(HTTP_200=PracticeOut, HTTP_404=ErrorOut, HTTP_422=ErrorOut),
    tags=TAGS,
)
def try_first(company_id, key):
    """A practice run of the post's work on the company's records. Nothing is saved."""
    return PracticeOut(task_id=posts.practice(g.company_id, key, actor=_actor()))


@bp.post(f"{PATH}/<string:key>/person")
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=PersonIn,
    resp=Response(HTTP_200=PostOut, HTTP_404=ErrorOut, HTTP_409=ErrorOut, HTTP_422=ErrorOut),
    tags=TAGS,
)
def a_person(company_id, key):
    """A person who already does this is marked as the one who holds the post."""
    body: PersonIn = request.context.json
    if body.proposal_id:
        management.add_post(
            g.company_id,
            key,
            kind="person",
            name=body.name,
            proposal_id=body.proposal_id,
            actor=_actor(),
        )
    else:
        posts.mark_person(g.company_id, key, name=body.name, actor=_actor())
    return _out(posts.get_post(g.company_id, key))


@bp.post(f"{PATH}/<string:key>/remove")
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=EmptyIn,
    resp=Response(HTTP_200=PostOut, HTTP_404=ErrorOut, HTTP_409=ErrorOut),
    tags=TAGS,
)
def remove(company_id, key):
    """Take the post away. What needs it waits; its open work is cancelled."""
    posts.remove_post(g.company_id, key, actor=_actor())
    return _out(posts.get_post(g.company_id, key))


class TeamRowIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str | None = Field(default=None, max_length=80)
    kind: Literal["ai", "person"]
    title: str = Field(default="", max_length=120)
    name: str = Field(default="", max_length=120)
    department_id: uuid.UUID | None = None
    # A fixed department that the company does not have yet, by its key
    department_key: str | None = Field(default=None, max_length=40)


class TeamPlanIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    group_id: uuid.UUID
    rows: list[TeamRowIn] = Field(min_length=1, max_length=team_plan.MOST)


class AddedOut(BaseModel):
    id: uuid.UUID
    name: str


class TeamPlanOut(BaseModel):
    added: list[AddedOut]


@bp.post("/companies/<uuid:company_id>/team-plan")
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=TeamPlanIn,
    resp=Response(HTTP_200=TeamPlanOut, HTTP_404=ErrorOut, HTTP_409=ErrorOut, HTTP_422=ErrorOut),
    tags=TAGS,
)
def add_team(company_id):
    """ "Add these": the ticked rows of a team card, all or nothing, and only once."""
    body: TeamPlanIn = request.context.json
    members = team_plan.apply(
        g.company_id, body.group_id, [row.model_dump() for row in body.rows], actor=_actor()
    )
    return TeamPlanOut(added=[AddedOut(id=m.id, name=m.display_name) for m in members])
