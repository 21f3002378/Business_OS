"""People who work in the company, and the links that bring them in (sprint 12)."""

import uuid

from flask import Blueprint, g, request
from flask_security import auth_required, current_user
from pydantic import BaseModel, ConfigDict, Field
from spectree import Response

from app.api.schemas import ErrorOut
from app.api.spec import spec
from app.core.history import Actor
from app.core.scope import company_access
from app.models.org import Member
from app.services.accounts import invitations
from app.services.company.people import (
    MOST_AT_ONCE,
    add_many,
    add_person,
    change_person,
    get_person,
    let_go,
    list_people,
    take_login_away,
)

bp = Blueprint("people", __name__)
TAGS = ["People"]
PATH = "/companies/<uuid:company_id>/people"


class PersonIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    title: str = Field(min_length=1, max_length=120)
    department_id: uuid.UUID | None = None
    reports_to_id: uuid.UUID | None = None
    skills: list[str] = Field(default_factory=list, max_length=20)


class CardPersonIn(BaseModel):
    """One row of the card that the CEO made from a sentence. An empty name takes the title."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=120)
    name: str = Field(default="", max_length=120)
    skills: list[str] = Field(default_factory=list, max_length=20)


class ManyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    group_id: uuid.UUID = Field(description="The card. The same one twice adds the people once")
    department_id: uuid.UUID | None = None
    people: list[CardPersonIn] = Field(min_length=1, max_length=MOST_AT_ONCE)


class PersonChangeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=120)
    title: str | None = Field(default=None, min_length=1, max_length=120)
    department_id: uuid.UUID | None = None
    reports_to_id: uuid.UUID | None = None
    skills: list[str] | None = Field(default=None, max_length=20)


class PersonOut(BaseModel):
    id: uuid.UUID
    name: str
    title: str
    department_id: uuid.UUID | None
    reports_to_id: uuid.UUID | None
    skills: list[str]
    status: str
    has_login: bool
    # "staff" or "password" while a link still works; only the owner is told
    open_link: str | None = None


class PeopleOut(BaseModel):
    people: list[PersonOut]


class ManyOut(BaseModel):
    people: list[PersonOut]
    already: bool = Field(description="True when this card was saved before")


class LinkOut(BaseModel):
    path: str = Field(description="Where the link leads, to be put after the address of the app")
    expires_in_days: int


class LookIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=10, max_length=200)


class LookOut(BaseModel):
    kind: str
    company_name: str | None
    person_name: str | None
    email: str | None


class AcceptIn(LookIn):
    email: str | None = Field(default=None, max_length=254)
    password: str = Field(default="", max_length=200)


class DoneOut(BaseModel):
    done: bool = True


def _out(member: Member, links: dict | None = None) -> PersonOut:
    return PersonOut(
        id=member.id,
        name=member.display_name,
        title=member.title,
        department_id=member.department_id,
        reports_to_id=member.reports_to_id,
        skills=list(member.skills or []),
        status=member.status,
        has_login=member.user_id is not None,
        open_link=(links or {}).get(member.id),
    )


def _actor() -> Actor:
    return Actor.for_user(current_user)


@bp.get(PATH)
@auth_required()
@company_access(role="staff")
@spec.validate(resp=Response(HTTP_200=PeopleOut, HTTP_404=ErrorOut), tags=TAGS)
def people(company_id):
    """Everybody who is a person here. Only the owner sees who has a login or a link."""
    owner = g.company_role == "owner"
    links = invitations.open_links(g.company_id) if owner else {}
    out = []
    for member in list_people(g.company_id):
        person = _out(member, links)
        if not owner:
            person.has_login = False
        out.append(person)
    return PeopleOut(people=out)


@bp.post(PATH)
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=PersonIn,
    resp=Response(HTTP_200=PersonOut, HTTP_403=ErrorOut, HTTP_422=ErrorOut),
    tags=TAGS,
)
def add(company_id):
    """Add a person. They get a login only with a link that you give them."""
    body: PersonIn = request.context.json
    member = add_person(
        g.company_id,
        name=body.name,
        title=body.title,
        department_id=body.department_id,
        reports_to_id=body.reports_to_id,
        skills=body.skills,
        actor=_actor(),
    )
    return _out(member)


@bp.post(f"{PATH}/many")
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=ManyIn,
    resp=Response(HTTP_200=ManyOut, HTTP_403=ErrorOut, HTTP_422=ErrorOut),
    tags=TAGS,
)
def add_all(company_id):
    """Add the people of a card, all or none. The same card pressed twice adds them once."""
    body: ManyIn = request.context.json
    members, already = add_many(
        g.company_id,
        body.group_id,
        [each.model_dump() for each in body.people],
        department_id=body.department_id,
        actor=_actor(),
    )
    return ManyOut(people=[_out(member) for member in members], already=already)


@bp.post(f"{PATH}/<uuid:member_id>")
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=PersonChangeIn,
    resp=Response(HTTP_200=PersonOut, HTTP_404=ErrorOut, HTTP_409=ErrorOut, HTTP_422=ErrorOut),
    tags=TAGS,
)
def change(company_id, member_id):
    """Change what is sent: name, job title, department, boss, skills."""
    body: PersonChangeIn = request.context.json
    sent = body.model_dump(exclude_unset=True)
    changes = {("display_name" if key == "name" else key): value for key, value in sent.items()}
    if changes.get("display_name") is None:
        changes.pop("display_name", None)
    if changes.get("title") is None:
        changes.pop("title", None)
    if "skills" in changes and changes["skills"] is None:
        changes["skills"] = []
    return _out(change_person(g.company_id, member_id, changes, actor=_actor()))


@bp.post(f"{PATH}/<uuid:member_id>/leave")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=PersonOut, HTTP_404=ErrorOut), tags=TAGS)
def leave(company_id, member_id):
    """The person leaves. Their login stops working here; the work they did keeps their name."""
    return _out(let_go(g.company_id, member_id, actor=_actor()))


@bp.post(f"{PATH}/<uuid:member_id>/remove-login")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=PersonOut, HTTP_404=ErrorOut), tags=TAGS)
def remove_login(company_id, member_id):
    """Take the login away and keep the person. A new link can bring them back."""
    member = get_person(g.company_id, member_id)
    take_login_away(g.company_id, member, actor=_actor())
    return _out(get_person(g.company_id, member_id))


def _link(token: str) -> LinkOut:
    return LinkOut(path=f"/join#{token}", expires_in_days=invitations.LIFETIME.days)


@bp.post(f"{PATH}/<uuid:member_id>/invite")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=LinkOut, HTTP_404=ErrorOut, HTTP_409=ErrorOut), tags=TAGS)
def invite(company_id, member_id):
    """A link for a person who has no login. It works once, for seven days. Shown only now."""
    return _link(invitations.invite_person(g.company_id, member_id, actor=_actor()))


@bp.post(f"{PATH}/<uuid:member_id>/password-link")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=LinkOut, HTTP_404=ErrorOut, HTTP_409=ErrorOut), tags=TAGS)
def password_link(company_id, member_id):
    """A link with which a person chooses a new password."""
    return _link(invitations.password_link(g.company_id, member_id, actor=_actor()))


@bp.post(f"{PATH}/<uuid:member_id>/cancel-link")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=DoneOut, HTTP_404=ErrorOut), tags=TAGS)
def cancel_link(company_id, member_id):
    invitations.cancel_link(g.company_id, member_id, actor=_actor())
    return DoneOut()


@bp.post("/invitations/look")
@spec.validate(json=LookIn, resp=Response(HTTP_200=LookOut, HTTP_403=ErrorOut), tags=TAGS)
def look():
    """Who the link is for. No login needed; a wrong link always gets the same answer."""
    found = invitations.look(request.context.json.token)
    return LookOut(
        kind=found.kind,
        company_name=found.company_name,
        person_name=found.person_name,
        email=found.email,
    )


@bp.post("/invitations/accept")
@spec.validate(
    json=AcceptIn,
    resp=Response(HTTP_200=DoneOut, HTTP_403=ErrorOut, HTTP_409=ErrorOut, HTTP_422=ErrorOut),
    tags=TAGS,
)
def accept():
    """Use the link: make the login, or set the new password. Then log in as usual."""
    body: AcceptIn = request.context.json
    invitations.accept(
        body.token,
        email=body.email,
        password=body.password,
        logged_in=current_user if current_user.is_authenticated else None,
    )
    return DoneOut()
