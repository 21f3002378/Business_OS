"""Versions of the company's own definitions (sprint 47): its own step lists, checklists and text
plans (S47-03), its own versions of workflows (S47-04), and the history with **Go back**
(S47-05). Owner only: staff get 403, another company's owner 404 (D311). Each press calls a
service; nothing changes by a sentence (D81).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from flask import Blueprint, g, request
from flask_security import auth_required, current_user
from pydantic import BaseModel, ConfigDict, Field
from spectree import Response

from app.api.schemas import ErrorOut
from app.api.spec import spec
from app.core.history import Actor
from app.core.scope import company_access
from app.services.company import definitions, own_lists, own_workflows

bp = Blueprint("definitions", __name__)
TAGS = ["Versions"]
BASE = "/companies/<uuid:company_id>"
LIST_KIND = "<any(steps, checklist, text):kind>"
HISTORY_KIND = "<any(post, workflow, steps, checklist, text, form):kind>"
_ERRORS = {"HTTP_404": ErrorOut, "HTTP_409": ErrorOut, "HTTP_422": ErrorOut}


def _actor() -> Actor:
    return Actor.for_user(current_user)


def _language() -> str:
    return getattr(current_user, "language", None) or "en"


class EmptyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ValuesIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    values: dict[str, Any] = Field(
        description="Only what the page allows; anything else is refused"
    )


class NewPlanIn(ValuesIn):
    title: str = Field(min_length=1, max_length=60)
    values: dict[str, Any] = Field(default_factory=dict)


# --- Lists (S47-03) -----------------------------------------------------------------------------


class ListOut(BaseModel):
    kind: Literal["steps", "checklist", "text"]
    kind_label: str
    key: str
    title: str
    version: int
    state: str
    as_it_came: bool = Field(description="True: the file's words; False: the owner's version")
    yours: bool = Field(description="The company has its own copy")
    label: str = Field(description="'Version 2, yours' or 'Version 1, as it came'")
    used_by: list[str] = Field(description="The titles of the posts that read it")


class ListsOut(BaseModel):
    lists: list[ListOut]


class OneListOut(ListOut):
    body: dict[str, Any] = Field(description="The list in use, as its model keeps it")
    locked: list[str] = Field(description="Keys of points the app checks: shown, never changed")
    locked_label: str
    fields: dict[str, str] = Field(description="The labels of the editor in the user's language")
    bounds: dict[str, Any] = Field(description="The limits of each value, from own_lists.json")


def _one(kind: str, key: str) -> OneListOut:
    return OneListOut(**own_lists.one_list(g.company_id, kind, key, _language()))


@bp.get(f"{BASE}/lists/own")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=ListsOut, **_ERRORS), tags=TAGS)
def company_lists(company_id):
    """Each step list, checklist and text plan the company uses or owns."""
    return ListsOut(
        lists=[ListOut(**each) for each in own_lists.company_lists(g.company_id, _language())]
    )


@bp.get(f"{BASE}/lists/{LIST_KIND}/<key>")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=OneListOut, **_ERRORS), tags=TAGS)
def one_list(company_id, kind, key):
    """One list for its editor."""
    return _one(kind, key)


@bp.post(f"{BASE}/lists/{LIST_KIND}/<key>/copy")
@auth_required()
@company_access(role="owner")
@spec.validate(json=EmptyIn, resp=Response(HTTP_201=OneListOut, **_ERRORS), tags=TAGS)
def copy_list(company_id, kind, key):
    """**Make your own copy**: the file as the company's version 1."""
    own_lists.copy(g.company_id, kind, key, actor=_actor())
    return _one(kind, key), 201


@bp.put(f"{BASE}/lists/{LIST_KIND}/<key>")
@auth_required()
@company_access(role="owner")
@spec.validate(json=ValuesIn, resp=Response(HTTP_200=OneListOut, **_ERRORS), tags=TAGS)
def change_list(company_id, kind, key):
    """**Save**: the next version, within what the page allows."""
    body: ValuesIn = request.context.json
    own_lists.change(g.company_id, kind, key, body.values, actor=_actor())
    return _one(kind, key)


@bp.post(f"{BASE}/lists/text")
@auth_required()
@company_access(role="owner")
@spec.validate(json=NewPlanIn, resp=Response(HTTP_201=OneListOut, **_ERRORS), tags=TAGS)
def new_text_plan(company_id):
    """**Make your own** text plan, from the plain template."""
    body: NewPlanIn = request.context.json
    row = own_lists.new_plan(g.company_id, body.title, body.values, actor=_actor())
    return _one("text", row.key), 201


# --- Workflows (S47-04) -------------------------------------------------------------------------


class StepOut(BaseModel):
    key: str
    kind: str
    number: int = Field(description="Steps with the same number happen at the same time")
    name: str
    line: str = Field(description="The step in plain words")
    optional: bool = Field(description="May be switched off")
    off: bool
    after: list[str] = Field(description="The steps it waits for now")
    fixed_after: list[str] = Field(description="The waits its file set: never removed")


class SettingOut(BaseModel):
    key: str
    label: str
    unit: Literal["days", "count"]
    unit_label: str
    lowest: int
    highest: int
    default: int
    value: int = Field(description="The value in use")


class WorkflowCardOut(BaseModel):
    key: str
    title: str
    version: int
    as_it_came: bool
    label: str = Field(description="'Version 2, yours' or 'Version 1, as it came'")
    enabled: bool = Field(description="False: it waits for a post")
    starts_when: list[str]
    steps: list[StepOut]
    lead: str = Field(description="The leader's line, last, with the result")
    settings: list[SettingOut]
    switchable: list[str] = Field(description="Keys of the steps that may be switched off")


class WorkflowsOut(BaseModel):
    workflows: list[WorkflowCardOut]


class PreviewOut(BaseModel):
    lines: list[str] = Field(description="What changes, in code's words")
    problems: list[str] = Field(description="Why it cannot be saved; empty: it can")


class VersionSavedOut(BaseModel):
    version: int
    workflow: WorkflowCardOut


@bp.get(f"{BASE}/workflows")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=WorkflowsOut, **_ERRORS), tags=TAGS)
def list_workflows(company_id):
    """Each workflow of the company in plain words, with the version in use."""
    return WorkflowsOut(
        workflows=[
            WorkflowCardOut(**card) for card in own_workflows.cards(g.company_id, _language())
        ]
    )


@bp.post(f"{BASE}/workflows/<key>/preview")
@auth_required()
@company_access(role="owner")
@spec.validate(json=ValuesIn, resp=Response(HTTP_200=PreviewOut, **_ERRORS), tags=TAGS)
def preview_workflow(company_id, key):
    """What would change with these values. Nothing is saved."""
    body: ValuesIn = request.context.json
    return PreviewOut(**own_workflows.preview(g.company_id, key, body.values, _language()))


@bp.post(f"{BASE}/workflows/<key>/versions")
@auth_required()
@company_access(role="owner")
@spec.validate(json=ValuesIn, resp=Response(HTTP_201=VersionSavedOut, **_ERRORS), tags=TAGS)
def save_workflow_version(company_id, key):
    """**Save as version N**: runs started before keep theirs."""
    body: ValuesIn = request.context.json
    row = own_workflows.save_version(g.company_id, key, body.values, actor=_actor())
    card = own_workflows.card_of(g.company_id, key, _language())
    return VersionSavedOut(version=row.version, workflow=WorkflowCardOut(**card)), 201


# --- History and Go back (S47-05) ---------------------------------------------------------------


class HistoryLineOut(BaseModel):
    version: int
    state: str
    state_label: str
    label: str = Field(description="'Version 3, yours' or 'Version 1, as it came'")
    as_it_came: bool
    in_use: bool
    made_by: int | None = Field(description="The user who made it; null: it came with the app")
    made_by_you: bool
    made_on: datetime | None = Field(description="Null for a file never changed")
    based_on: str | None
    change: list[str] = Field(description="What changed against the version before")
    exam: dict[str, Any] | None = Field(description="Own posts: the result of the examples")


class HistoryOut(BaseModel):
    kind: str
    key: str
    history: list[HistoryLineOut] = Field(description="Newest first")


class GoBackIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int = Field(ge=1)


class GoBackOut(BaseModel):
    kind: str
    key: str
    from_version: int | None = Field(description="The version in use before")
    to_version: int = Field(description="The version gone back to")
    new_version: int = Field(description="The new version, with the words of to_version")


@bp.get(f"{BASE}/definitions/{HISTORY_KIND}/<key>/history")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=HistoryOut, **_ERRORS), tags=TAGS)
def history(company_id, kind, key):
    """Every version, who made it, when, and what changed."""
    lines = definitions.history(g.company_id, kind, key, _language())
    return HistoryOut(
        kind=kind,
        key=key,
        history=[
            HistoryLineOut(**line, made_by_you=line["made_by"] == current_user.id) for line in lines
        ],
    )


@bp.post(f"{BASE}/definitions/{HISTORY_KIND}/<key>/go-back")
@auth_required()
@company_access(role="owner")
@spec.validate(json=GoBackIn, resp=Response(HTTP_200=GoBackOut, **_ERRORS), tags=TAGS)
def go_back(company_id, kind, key):
    """**Go back to version N**: one press; a new version with N's words."""
    body: GoBackIn = request.context.json
    done = definitions.go_back(g.company_id, kind, key, body.version, actor=_actor())
    return GoBackOut(
        kind=kind,
        key=key,
        from_version=done["from"],
        to_version=done["to"],
        new_version=done["new"],
    )
