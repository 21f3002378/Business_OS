"""Skill packs for people: what one click fills in (S17-05). No company data in it."""

from flask import Blueprint, request
from flask_security import auth_required
from pydantic import BaseModel, Field
from spectree import Response

from app.api.spec import spec
from app.services.company import skill_packs

bp = Blueprint("skill_packs", __name__)
TAGS = ["People"]


class TitleIn(BaseModel):
    title: str = Field(default="", max_length=120)


class PackOut(BaseModel):
    key: str
    label: str
    words: list[str] = Field(description="At most eight skills, filled in with one click")


class PacksOut(BaseModel):
    packs: list[PackOut]


@bp.get("/skill-packs")
@auth_required()
@spec.validate(query=TitleIn, resp=Response(HTTP_200=PacksOut), tags=TAGS)
def list_packs():
    """The packs that fit a job title; without a title all of them."""
    title = request.context.query.title.strip()
    found = skill_packs.packs_for(title) if title else list(skill_packs.load_packs())
    return PacksOut(packs=[PackOut(key=p.key, label=p.label, words=p.words) for p in found])
