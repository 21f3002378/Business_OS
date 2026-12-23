"""The Posts page's routes (S46-04, S46-06, D292): settings, what Zoya may use, the month's plan
and **Use this plan**. Owner only: a staff login is refused as the routes of sprint 45 are, a
company that does not use the pack or another company's owner gets 404. Every press calls a
service directly; nothing is approved by a sentence (D81) and nothing is posted (D103).
"""

from __future__ import annotations

import uuid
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
from app.packs.social import material, plans
from app.packs.social import settings as social_settings
from app.packs.social.platforms import plan_rules, platforms, said, words

bp = Blueprint("social", __name__)
TAGS = ["Posts"]
KEY = "social"
BASE = "/companies/<uuid:company_id>/social"
_ERRORS = {"HTTP_403": ErrorOut, "HTTP_404": ErrorOut, "HTTP_409": ErrorOut, "HTTP_422": ErrorOut}


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class SettingsIn(_In):
    platforms: dict[str, int] = Field(description="{platform key: posts a month}")
    goal: str = Field(max_length=30)
    goal_item_id: uuid.UUID | None = Field(default=None, description="The product of 'Sell more'")
    tags: list[str] = Field(default_factory=list, max_length=40)
    contact_line: str = Field(default="", max_length=400)


class SettingsOut(BaseModel):
    settings: dict[str, Any] | None = Field(description="None until the owner saved them once")
    choices: dict[str, Any] = Field(description="Platforms with their formats, goals, bounds")


class MaterialOut(BaseModel):
    work: list[dict[str, Any]]
    clips: list[dict[str, Any]]
    products: list[dict[str, Any]]


class MayPostIn(_In):
    value: bool


class MayPostOut(BaseModel):
    enquiry_id: str
    value: bool


class AboutIn(_In):
    text: str = Field(default="", max_length=400)


class AboutOut(BaseModel):
    item_id: str
    about: str


class StartIn(_In):
    month: str | None = Field(default=None, description="YYYY-MM; this month by default")


class StartOut(BaseModel):
    task_id: uuid.UUID
    started: bool = Field(description="False: this month's plan was started today already")


class PlansIn(BaseModel):
    month: str | None = Field(default=None, description="YYYY-MM; this month by default")


class PlanOut(BaseModel):
    id: str
    month: str = Field(description="The first day of the month planned")
    state: str = Field(description="proposed, accepted or outdated")
    state_label: str
    by_code: bool = Field(description="Code planned: the model's answer had no valid pick")
    goals: list[str]
    facts: list[str] = Field(description="The lines of what worked that the plan read")
    problems: list[str]
    decided_at: str | None
    created_at: str | None
    posts: list[dict[str, Any]] = Field(description="By day: platform, format, day, material...")


class PlansOut(BaseModel):
    month: str
    plans: list[PlanOut] = Field(description="Newest first, each with its posts by day")
    planning: bool = Field(description="Zoya is planning now")
    task_id: uuid.UUID | None


class AcceptIn(_In):
    post_ids: list[uuid.UUID] = Field(min_length=1, max_length=40)


def _actor() -> Actor:
    return Actor.for_user(current_user)


def _language() -> str:
    return "hi" if (request.accept_languages.best_match(["en", "hi"]) == "hi") else "en"


def _today():
    from app.services.company.companies import get_company, today_in

    return today_in(get_company(g.company_id))


def choices(language: str = "en") -> dict[str, Any]:
    rules = plan_rules()
    return {
        "platforms": [
            {
                "key": each.key,
                "name": said(each.name.model_dump(), language),
                "formats": [
                    {"key": one.key, "label": said(one.label.model_dump(), language)}
                    for one in each.formats
                ],
                "usual_days": list(each.usual_days),
                "usual_time": each.usual_time,
            }
            for each in platforms().values()
        ],
        "goals": [{"key": each.key, "label": getattr(each, language)} for each in rules.goals],
        "per_month": {"fewest": rules.per_month.fewest, "most": rules.per_month.most},
        "most_tags": rules.most_tags,
        "most_contact_chars": rules.most_contact_chars,
        "most_about_chars": rules.most_about_chars,
        "post_states": {
            key: said(entry, language) for key, entry in words()["post_states"].items()
        },
    }


@bp.get(f"{BASE}/settings")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(resp=Response(HTTP_200=SettingsOut, **_ERRORS), tags=TAGS)
def get_settings(company_id):
    """Where the business posts, how often, the goal, the hashtags and the contact line."""
    return SettingsOut(
        settings=social_settings.get_settings(g.company_id), choices=choices(_language())
    )


@bp.put(f"{BASE}/settings")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(json=SettingsIn, resp=Response(HTTP_200=SettingsOut, **_ERRORS), tags=TAGS)
def put_settings(company_id):
    """Save: every value is checked by code; 422 names each problem."""
    body: SettingsIn = request.context.json
    kept = social_settings.save_settings(g.company_id, body.model_dump(mode="json"), actor=_actor())
    return SettingsOut(settings=kept, choices=choices(_language()))


@bp.get(f"{BASE}/material")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(resp=Response(HTTP_200=MaterialOut, **_ERRORS), tags=TAGS)
def list_material(company_id):
    """What Zoya may use: finished work with its switch, short clips, products with photos."""
    return MaterialOut(**material.page_of(g.company_id, _today(), _language()))


@bp.post(f"{BASE}/material/orders/<uuid:enquiry_id>/may-post")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(json=MayPostIn, resp=Response(HTTP_200=MayPostOut, **_ERRORS), tags=TAGS)
def may_post(company_id, enquiry_id):
    """May be posted: the owner's word for one finished work (ask your client first)."""
    body: MayPostIn = request.context.json
    done = material.set_may_post(g.company_id, enquiry_id, body.value, actor=_actor())
    return MayPostOut(**done)


@bp.put(f"{BASE}/material/items/<uuid:item_id>/about")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(json=AboutIn, resp=Response(HTTP_200=AboutOut, **_ERRORS), tags=TAGS)
def set_about(company_id, item_id):
    """About this product: one short line that the posts may use."""
    body: AboutIn = request.context.json
    return AboutOut(**material.set_about(g.company_id, item_id, body.text, actor=_actor()))


@bp.post(f"{BASE}/plans/start")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(json=StartIn, resp=Response(HTTP_200=StartOut, **_ERRORS), tags=TAGS)
def start_plan(company_id):
    """Plan the month: Zoya plans at once (the rest of this month by default), once a day."""
    body: StartIn = request.context.json
    task, created = plans.start(g.company_id, actor=_actor(), month=body.month)
    return StartOut(task_id=task.id, started=created)


@bp.get(f"{BASE}/plans")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(query=PlansIn, resp=Response(HTTP_200=PlansOut, **_ERRORS), tags=TAGS)
def list_plans(company_id):
    """The plans of a month, newest first, and whether Zoya is planning now."""
    query: PlansIn = request.context.query
    month = plans.month_of_text(_today(), query.month)
    language = _language()
    running = plans.planning(g.company_id)
    return PlansOut(
        month=month.isoformat()[:7],
        plans=[
            PlanOut(**plans.plan_out(each, language))
            for each in plans.plans_of_month(g.company_id, month)
        ],
        planning=running is not None,
        task_id=running.id if running else None,
    )


@bp.post(f"{BASE}/plans/<uuid:plan_id>/accept")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(json=AcceptIn, resp=Response(HTTP_200=PlanOut, **_ERRORS), tags=TAGS)
def accept_plan(company_id, plan_id):
    """Use this plan: the ticked posts are planned, the others skipped. Only this press."""
    body: AcceptIn = request.context.json
    plan = plans.accept(g.company_id, plan_id, body.post_ids, actor=_actor())
    return PlanOut(**plans.plan_out(plan, _language()))
