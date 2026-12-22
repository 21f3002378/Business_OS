"""What the AI did and may do in a company: its use, its budget, what runs by itself."""

import uuid
from dataclasses import asdict
from datetime import date

from flask import Blueprint, g, request
from flask_security import auth_required, current_user
from pydantic import BaseModel, ConfigDict, Field
from spectree import Response

from app.api.schemas import ErrorOut
from app.api.spec import spec
from app.core.history import Actor
from app.core.scope import company_access
from app.engine import recipes
from app.services.work import budgets, use

bp = Blueprint("use", __name__)
TAGS = ["Use"]
BASE = "/companies/<uuid:company_id>"


class SumOut(BaseModel):
    calls: int
    tokens: int
    credits: int


class DayOut(SumOut):
    day: date


class MemberUseOut(SumOut):
    member_id: uuid.UUID | None
    name: str
    title: str
    kind: str
    department: str | None


class NamedUseOut(SumOut):
    name: str


class BudgetOut(BaseModel):
    monthly_credits: int | None
    spent: int
    near: bool


class UseOut(BaseModel):
    credits_on: bool
    today: SumOut
    month: SumOut
    forecast: int = Field(description="Credits of the month, or calls while credits are off")
    by_day: list[DayOut]
    by_member: list[MemberUseOut]
    by_department: list[NamedUseOut]
    by_level: list[NamedUseOut]
    by_kind: list[NamedUseOut]
    budget: BudgetOut


class UseIn(BaseModel):
    days: int = Field(default=30, ge=1, le=92)


class LoginUseOut(BaseModel):
    credits_on: bool
    calls: int
    credits: int


class BudgetIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    monthly_credits: int | None = Field(ge=0, le=budgets.MOST, description="Null: no budget")


class RecipeOut(BaseModel):
    key: str
    enabled: bool
    when: str
    what: str
    who: list[str]
    waits_for_a_post: bool


class RecipesOut(BaseModel):
    recipes: list[RecipeOut]


class SwitchIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool


def _actor() -> Actor:
    return Actor.for_user(current_user)


def _budget(found: budgets.Budget) -> BudgetOut:
    return BudgetOut(monthly_credits=found.monthly_credits, spent=found.spent, near=found.near)


@bp.get(f"{BASE}/use")
@auth_required()
@company_access(role="owner")
@spec.validate(
    query=UseIn,
    resp=Response(HTTP_200=UseOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut),
    tags=TAGS,
)
def company_use(company_id):
    """Calls, tokens and credits: today, this month, and by employee, department and level."""
    query: UseIn = request.context.query
    found = use.company_use(g.company_id, days=query.days)
    return UseOut(**found, budget=_budget(budgets.of(g.company_id)))


@bp.get("/wallet/use")
@auth_required()
@spec.validate(resp=Response(HTTP_200=LoginUseOut), tags=TAGS)
def login_use():
    """This month, for all companies this login owns."""
    return LoginUseOut(**use.login_use(current_user.id))


@bp.put(f"{BASE}/budget")
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=BudgetIn,
    resp=Response(HTTP_200=BudgetOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut),
    tags=TAGS,
)
def set_budget(company_id):
    body: BudgetIn = request.context.json
    return _budget(budgets.set_budget(g.company_id, body.monthly_credits, actor=_actor()))


@bp.get(f"{BASE}/recipes")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=RecipesOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut), tags=TAGS)
def list_recipes(company_id):
    """What runs by itself in this company, each with its switch."""
    found = recipes.list_recipes(g.company_id)
    return RecipesOut(recipes=[RecipeOut(**asdict(each)) for each in found])


@bp.put(f"{BASE}/recipes/<key>")
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=SwitchIn,
    resp=Response(HTTP_200=RecipeOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut),
    tags=TAGS,
)
def switch_recipe(company_id, key):
    body: SwitchIn = request.context.json
    return RecipeOut(**asdict(recipes.switch(g.company_id, key, body.enabled, actor=_actor())))
