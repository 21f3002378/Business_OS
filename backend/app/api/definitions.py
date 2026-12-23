"""Versions of the company's own definitions (sprint 47): its own step lists, checklists and text
plans (S47-03), its own versions of workflows (S47-04), the history with **Go back** (S47-05),
and the owner's own posts: the form, Save, Test with my examples, Add and Use this version
(S47-06 to S47-08). Owner only: staff get 403, another company's owner 404 (D311). Each press
calls a service; nothing changes by a sentence (D81).
"""

from __future__ import annotations

import uuid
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
from app.services.company import definitions, own_lists, own_posts, own_workflows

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


# --- Your own post (S47-06 to S47-08) -----------------------------------------------------------

OWN = f"{BASE}/own-posts"
VERSION = f"{OWN}/<key>/versions/<int:version>"


class DesignIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    design: dict[str, Any] = Field(
        description="The form: title, does, department, works, then, lines, never, schedule, "
        "credits_a_month, examples. Checked by code; anything unknown is refused with a sentence"
    )


class AddIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, max_length=120)


class WhoOut(BaseModel):
    member_id: uuid.UUID
    name: str
    title: str


class HolderOut(BaseModel):
    id: uuid.UUID
    name: str
    kind: str
    status: str


class OwnPostOut(BaseModel):
    key: str = Field(description="own_1, own_2, ...")
    version: int = Field(description="The version shown")
    newest_version: int
    in_use_version: int | None = Field(description="The version its member works with; none")
    state: str = Field(description="draft, probation, active or retired")
    state_label: str
    design: dict[str, Any] = Field(description="The design as code keeps it (sort keys, pins)")
    exam: dict[str, Any] | None = Field(
        description="{right, tried, dangerous, on, model, passed, lines}; none: not tested"
    )
    exam_line: str = Field(description="'Passed: 5 of 5, 23 Dec', or 'For a person until ...'")
    passed: bool
    member: HolderOut | None = Field(description="Who holds the post; none: nobody")
    reports_to: WhoOut | None = Field(description="Chosen by code (D157), shown, never chosen")
    price: int = Field(description="The credits a test costs")
    price_line: str
    can_test: bool
    can_add: bool
    can_use: bool


class OwnPostSummaryOut(BaseModel):
    key: str
    title: str
    department: str
    version: int
    state: str
    state_label: str
    exam_line: str
    passed: bool
    holder: str | None = Field(description="ai or human; none: nobody")
    member_id: uuid.UUID | None
    holder_name: str | None


class OwnPostsOut(BaseModel):
    posts: list[OwnPostSummaryOut]


class AbilityOut(BaseModel):
    key: str
    label: str
    help: str
    answer: str = Field(description="The shape of the right answer: sort, must_say, values, points")
    tested: str | None = Field(description="'Tested: 20 of 20' from our exams")


class DepartmentOut(BaseModel):
    key: str
    name: str
    reports_to: WhoOut


class ChoiceOut(BaseModel):
    key: str
    label: str


class OwnFormOut(BaseModel):
    abilities: list[AbilityOut]
    departments: list[DepartmentOut]
    schedules: list[ChoiceOut]
    plans: list[dict[str, Any]] = Field(description="Text plans: ours and yours (ListOut)")
    checklists: list[dict[str, Any]] = Field(description="ListOut with its points")
    forms: list[dict[str, Any]] = Field(description="{key, title, fields: [{key, label}]}")
    bounds: dict[str, Any]
    reads_only: str
    price: int
    price_line: str


class PriceOut(BaseModel):
    credits: int
    line: str = Field(description="'This costs 10 credits. About a minute.'")


class ExamStartedOut(BaseModel):
    task_id: uuid.UUID
    is_new: bool = Field(description="False: a second press found the first test")


def _own(key: str, version: int | None = None) -> OwnPostOut:
    return OwnPostOut(**own_posts.card(g.company_id, key, version, _language()))


@bp.get(f"{OWN}/form")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=OwnFormOut, **_ERRORS), tags=TAGS)
def own_post_form(company_id):
    """What the form of an own post offers: the kinds of work, departments, lists, forms."""
    return OwnFormOut(**own_posts.form_of_the_page(g.company_id, _language()))


@bp.get(OWN)
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=OwnPostsOut, **_ERRORS), tags=TAGS)
def list_own_posts(company_id):
    """The company's own posts, for the Team page."""
    return OwnPostsOut(
        posts=[OwnPostSummaryOut(**each) for each in own_posts.summaries(g.company_id, _language())]
    )


@bp.post(OWN)
@auth_required()
@company_access(role="owner")
@spec.validate(json=DesignIn, resp=Response(HTTP_201=OwnPostOut, **_ERRORS), tags=TAGS)
def new_own_post(company_id):
    """**Save** a new own post: version 1, a draft. Nothing works yet."""
    body: DesignIn = request.context.json
    row = own_posts.save(g.company_id, None, body.design, actor=_actor())
    return _own(row.key, row.version), 201


@bp.get(f"{OWN}/<key>")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=OwnPostOut, **_ERRORS), tags=TAGS)
def one_own_post(company_id, key):
    """The newest version of an own post (``?version=N`` for another)."""
    version = request.args.get("version", type=int)
    return _own(key, version)


@bp.put(f"{OWN}/<key>")
@auth_required()
@company_access(role="owner")
@spec.validate(json=DesignIn, resp=Response(HTTP_200=OwnPostOut, **_ERRORS), tags=TAGS)
def change_own_post(company_id, key):
    """**Save** a change: the next version, a draft. A post in use keeps its version."""
    body: DesignIn = request.context.json
    row = own_posts.save(g.company_id, key, body.design, actor=_actor())
    return _own(key, row.version)


@bp.get(f"{VERSION}/exam-price")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=PriceOut, **_ERRORS), tags=TAGS)
def own_exam_price(company_id, key, version):
    """The price shown before **Test with my examples**."""
    own_posts.card(g.company_id, key, version)
    credits = own_posts.exam_price(g.company_id)
    return PriceOut(
        credits=credits, line=own_posts.said("words", "price", _language(), credits=credits)
    )


@bp.post(f"{VERSION}/exam")
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=EmptyIn,
    resp=Response(HTTP_200=ExamStartedOut, HTTP_201=ExamStartedOut, **_ERRORS),
    tags=TAGS,
)
def own_exam(company_id, key, version):
    """**Test with my examples**: a task on the CEO; its result goes into this version."""
    task, is_new = own_posts.test(g.company_id, key, version, actor=_actor())
    return ExamStartedOut(task_id=task.id, is_new=is_new), 201 if is_new else 200


@bp.post(f"{VERSION}/add")
@auth_required()
@company_access(role="owner")
@spec.validate(json=AddIn, resp=Response(HTTP_200=OwnPostOut, **_ERRORS), tags=TAGS)
def add_own_post(company_id, key, version):
    """**Add as AI (on probation)**: only a version whose examples all passed."""
    body: AddIn = request.context.json
    own_posts.add(g.company_id, key, version, name=body.name, actor=_actor())
    return _own(key, version)


@bp.post(f"{VERSION}/use")
@auth_required()
@company_access(role="owner")
@spec.validate(json=EmptyIn, resp=Response(HTTP_200=OwnPostOut, **_ERRORS), tags=TAGS)
def use_own_post(company_id, key, version):
    """**Use this version**: the post works with it, on probation again (D82)."""
    own_posts.use(g.company_id, key, version, actor=_actor())
    return _own(key, version)
