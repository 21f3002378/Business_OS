"""The Posts page's routes (S46-04, S46-06, S46-08 to S46-10, D292): settings, what Zoya may
use, the month's plan and **Use this plan**, the calendar, the week's pack with **I posted it**,
**Not this one**, **Write again**, **Show the price** and **Download all**, and the exports with
"What worked". Owner only: a staff login is refused as the routes of sprint 45 are, a company
that does not use the pack or another company's owner gets 404. Every press calls a service
directly; nothing is approved by a sentence (D81) and nothing is posted (D103).
"""

from __future__ import annotations

import base64
import binascii
import uuid
from datetime import date
from typing import Any

from flask import Blueprint, g, request, send_file
from flask_security import auth_required, current_user
from pydantic import BaseModel, ConfigDict, Field
from spectree import Response

from app.api.schemas import ErrorOut
from app.api.spec import spec
from app.core.errors import ValidationFailedError
from app.core.history import Actor
from app.core.scope import company_access
from app.engine.packs import pack_required
from app.packs.social import exports, material, pack_files, plans, week
from app.packs.social import settings as social_settings
from app.packs.social.platforms import plan_rules, platforms, said, word, words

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


# --- The calendar and the week's pack (S46-09) -----------------------------------------------


class MonthIn(BaseModel):
    month: str | None = Field(default=None, description="YYYY-MM; this month by default")


class CalendarOut(BaseModel):
    month: str
    posts: list[dict[str, Any]] = Field(
        description="The posts of the month's plan in use, by day: as in a plan, with files"
    )


class WeekOut(BaseModel):
    monday: str
    sunday: str
    posts: list[dict[str, Any]] = Field(
        description="By day: a plan's post with files [{id, kind, size, content_url}], link "
        "(work delivered outside the app), writing (Nikhil is at it), note (why it waits)"
    )
    earlier: list[dict[str, Any]] = Field(description="Earlier posts not marked as posted")
    size_bytes: int
    too_big: bool = Field(description="Download all is refused: download the files one by one")
    most_mb: int


class LinkIn(_In):
    link: str | None = Field(default=None, max_length=300)


class ValueIn(_In):
    value: bool


class PostOut(BaseModel):
    """One post as the week's pack shows it (the fields of a plan's post, and files, link,
    writing, note)."""

    model_config = ConfigDict(extra="allow")

    id: str
    state: str
    state_label: str
    texts: dict[str, Any]


class AgainOut(BaseModel):
    asked: bool = Field(description="False: Nikhil is writing it already")
    post: PostOut


def _monday(text: str) -> date:
    try:
        day = date.fromisoformat(text)
    except ValueError:
        day = None
    if day is None or day.weekday() != 0:
        message = word("errors.bad_week")
        raise ValidationFailedError(message, fields=[{"field": "monday", "message": message}])
    return day


def _post(post) -> PostOut:
    files = pack_files._files(post.company_id, pack_files.file_ids_of(post))
    return PostOut(**pack_files.post_in_pack(post, files, _language()))


@bp.get(f"{BASE}/calendar")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(query=MonthIn, resp=Response(HTTP_200=CalendarOut, **_ERRORS), tags=TAGS)
def calendar(company_id):
    """The month: every post of the plan in use, by day (a grid, or a list by week on a phone)."""
    query: MonthIn = request.context.query
    month = plans.month_of_text(_today(), query.month)
    last = material.month_days(month)[-1]
    rows = week._week_posts(g.company_id, month, last)
    files = pack_files._files(
        g.company_id, [each for row in rows for each in pack_files.file_ids_of(row)]
    )
    language = _language()
    return CalendarOut(
        month=month.isoformat()[:7],
        posts=[pack_files.post_in_pack(each, files, language) for each in rows],
    )


@bp.post(f"{BASE}/weeks/start")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(resp=Response(HTTP_200=StartOut, **_ERRORS), tags=TAGS)
def start_week(company_id):
    """Make this week's pack: the week's run at once (Nikhil is asked for the texts), once a day."""
    task, created = week.start(g.company_id, actor=_actor())
    return StartOut(task_id=task.id, started=created)


@bp.get(f"{BASE}/weeks/<monday>")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(resp=Response(HTTP_200=WeekOut, **_ERRORS), tags=TAGS)
def get_week(company_id, monday):
    """This week: each post with its file or link and its texts; the earlier ones not marked."""
    return WeekOut(**pack_files.week_of(g.company_id, _monday(monday), _language()))


@bp.get(f"{BASE}/weeks/<monday>/pack.zip")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
def week_zip(company_id, monday):
    """Download all: the week's files in the app and texts.txt, as one zip."""
    name, content = pack_files.pack_zip(g.company_id, _monday(monday), _language())
    answer = send_file(content, mimetype="application/zip", as_attachment=True, download_name=name)
    answer.headers["X-Content-Type-Options"] = "nosniff"
    return answer


@bp.post(f"{BASE}/posts/<uuid:post_id>/posted")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(json=LinkIn, resp=Response(HTTP_200=PostOut, **_ERRORS), tags=TAGS)
def posted(company_id, post_id):
    """I posted it: the owner's mark, with the link of the post if given. The app posts nothing."""
    body: LinkIn = request.context.json
    return _post(week.mark_posted(g.company_id, post_id, body.link, actor=_actor()))


@bp.post(f"{BASE}/posts/<uuid:post_id>/skip")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(resp=Response(HTTP_200=PostOut, **_ERRORS), tags=TAGS)
def skip_post(company_id, post_id):
    """Not this one: the post is skipped."""
    return _post(week.skip(g.company_id, post_id, actor=_actor()))


@bp.post(f"{BASE}/posts/<uuid:post_id>/write-again")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(resp=Response(HTTP_200=AgainOut, **_ERRORS), tags=TAGS)
def write_again(company_id, post_id):
    """Write again: Nikhil writes the texts once more (once while he is at it)."""
    asked = week.write_again(g.company_id, post_id, actor=_actor())
    post = week.post_of(g.company_id, post_id)
    return AgainOut(asked=asked, post=_post(post))


@bp.post(f"{BASE}/posts/<uuid:post_id>/show-price")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(json=ValueIn, resp=Response(HTTP_200=PostOut, **_ERRORS), tags=TAGS)
def show_price(company_id, post_id):
    """Show the price: the product's price may stand in the texts, which are written again."""
    body: ValueIn = request.context.json
    return _post(week.set_show_price(g.company_id, post_id, body.value, actor=_actor()))


# --- The exports and what worked (S46-10) ----------------------------------------------------

# 2 MB of file is a third more as text
_MOST_TEXT = 2 * 1024 * 1024 * 4 // 3 + 16


class ExportIn(_In):
    file_name: str = Field(min_length=1, max_length=160)
    content_base64: str = Field(max_length=_MOST_TEXT)
    sheet: str | None = Field(default=None, max_length=120, description="The sheet of a workbook")


class ExportLookOut(BaseModel):
    platform: str
    platform_name: str
    file_name: str
    sheet: str | None
    sheet_names: list[str]
    columns: list[dict[str, Any]] = Field(description="[{key, label, kind}]")
    rows: list[list[Any]] = Field(description="The first rows, as read")
    row_count: int
    problems: list[str]


class ExportOut(BaseModel):
    sheet_id: uuid.UUID
    platform: str
    name: str
    row_count: int


class NumbersOut(BaseModel):
    hints: list[str] = Field(description="How to get each platform's export")
    exports: list[dict[str, Any]] = Field(
        description="The newest export read of each platform: {platform, platform_name, "
        "sheet_id, name, rows, matched, created_at}"
    )
    lines: list[str] = Field(description="Code's lines of what worked; Zoya's next plan reads them")
    answers: list[dict[str, Any]] = Field(
        description="The kept answers: {result_id, question, chart, columns, rows, sentences}"
    )


def _file(body: ExportIn) -> bytes:
    try:
        return base64.b64decode(body.content_base64, validate=True)
    except binascii.Error:
        raise ValidationFailedError("The file did not arrive whole. Try again.") from None


@bp.post(f"{BASE}/exports/look")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(json=ExportIn, resp=Response(HTTP_200=ExportLookOut, **_ERRORS), tags=TAGS)
def look_at_export(company_id):
    """Read an export and say what would be saved. 422 for a file that is no export."""
    body: ExportIn = request.context.json
    found, platform = exports.look(g.company_id, body.file_name, _file(body), body.sheet)
    return ExportLookOut(
        platform=platform,
        platform_name=said(platforms()[platform].name.model_dump(), _language()),
        file_name=found.file_name,
        sheet=found.sheet,
        sheet_names=found.sheet_names,
        columns=[{"key": c.key, "label": c.label, "kind": c.kind} for c in found.columns],
        rows=found.rows,
        row_count=found.row_count,
        problems=found.problems,
    )


@bp.post(f"{BASE}/exports/save")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(json=ExportIn, resp=Response(HTTP_201=ExportOut, **_ERRORS), tags=TAGS)
def save_export(company_id):
    """Keep the export: Zoya's team reads its rows and works out what worked, with no AI."""
    body: ExportIn = request.context.json
    kept, platform = exports.save(
        g.company_id, body.file_name, _file(body), body.sheet, actor=_actor()
    )
    return ExportOut(
        sheet_id=kept.id, platform=platform, name=kept.name, row_count=kept.row_count
    ), 201


@bp.get(f"{BASE}/numbers")
@auth_required()
@company_access(role="owner")
@pack_required(KEY)
@spec.validate(resp=Response(HTTP_200=NumbersOut, **_ERRORS), tags=TAGS)
def numbers(company_id):
    """Numbers: the hints, the newest export of each platform and what worked."""
    return NumbersOut(**exports.numbers_page(g.company_id, _language()))
